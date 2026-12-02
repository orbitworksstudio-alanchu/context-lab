"""Budgeted selection with a recorded reason for every candidate.

Order of decisions:

1. Pinned files are always included first. If they alone exceed the budget,
   selection fails: the manifest is wrong, and silently dropping a pinned file
   would hide that.
2. Remaining candidates are taken in ranked order (see rank.py). A file is
   excluded when its score is below ``min_relevance``, when it duplicates a
   file already selected, or when it does not fit the remaining budget. A
   smaller, lower-ranked file may still fit after a larger one is skipped.
   ``min_relevance`` is compared with the normalized BM25 relevance, not the
   weighted score.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .corpus import Corpus
from .dedupe import DuplicatePair, duplicate_index, find_duplicates
from .manifest import Manifest
from .rank import Ranked, rank


class SelectionError(ValueError):
    pass


@dataclass
class Decision:
    path: str
    selected: bool
    reason: str
    tokens: int
    score: float
    bm25: float
    weight: float
    matched_terms: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return dict(self.__dict__)


@dataclass
class Selection:
    task: str
    budget: int
    decisions: List[Decision]
    duplicates: List[DuplicatePair] = field(default_factory=list)

    @property
    def selected(self) -> List[Decision]:
        return [d for d in self.decisions if d.selected]

    @property
    def tokens_used(self) -> int:
        return sum(d.tokens for d in self.selected)


def select(manifest: Manifest, corpus: Corpus, task: str, *, use_content: bool = True,
           use_weights: bool = True, dedupe: bool = True, min_relevance: Optional[float] = None,
           ordering: str = "score") -> Selection:
    missing = [s["path"] for s in corpus.skipped if s["reason"] == "pinned file not found"]
    if missing:
        raise SelectionError(f"pinned file(s) not found: {', '.join(missing)}")
    if not task.strip():
        raise SelectionError("task description must not be empty")
    threshold = manifest.min_relevance if min_relevance is None else min_relevance
    ranked = rank(corpus.documents, task, use_content=use_content, use_weights=use_weights)
    if ordering == "path":  # baseline strategy: ignore relevance entirely
        ranked = sorted(ranked, key=lambda r: r.doc.path)
    pairs = find_duplicates(corpus.documents, manifest.near_duplicate_threshold) if dedupe else []
    dup_of = duplicate_index(pairs)

    decisions: List[Decision] = []
    chosen: set = set()
    remaining = manifest.budget_tokens

    def decide(r: Ranked, selected: bool, reason: str) -> None:
        decisions.append(Decision(r.doc.path, selected, reason, r.doc.tokens, r.score, r.bm25,
                                  r.doc.weight if use_weights else 0.0, r.matched_terms))
        if selected:
            chosen.add(r.doc.path)

    for r in [r for r in ranked if r.doc.pinned]:
        if r.doc.tokens > remaining:
            raise SelectionError(
                f"pinned files need more than budget_tokens={manifest.budget_tokens}; "
                f"raise the budget or pin fewer files")
        remaining -= r.doc.tokens
        decide(r, True, "pinned")

    for r in [r for r in ranked if not r.doc.pinned]:
        twin = next((p for p in dup_of.get(r.doc.path, []) if ({p.a, p.b} - {r.doc.path}) & chosen), None)
        # The threshold applies to relevance alone: a path weight changes the
        # order of relevant files but cannot make an irrelevant file relevant.
        if ordering == "score" and r.normalized < threshold:
            decide(r, False, f"below min_relevance (relevance {r.normalized} < {threshold})")
        elif twin is not None:
            other = twin.b if twin.a == r.doc.path else twin.a
            decide(r, False, f"{twin.kind} duplicate of {other} ({twin.similarity})")
        elif r.doc.tokens > remaining:
            decide(r, False, f"does not fit remaining budget ({r.doc.tokens} > {remaining})")
        else:
            remaining -= r.doc.tokens
            decide(r, True, "ranked" if ordering == "score" else "path order")
    return Selection(task=task, budget=manifest.budget_tokens, decisions=decisions, duplicates=pairs)


def explain_table(selection: Selection) -> str:
    lines = [
        f"Task: {selection.task}",
        f"Budget: {selection.tokens_used}/{selection.budget} tokens used by "
        f"{len(selection.selected)} of {len(selection.decisions)} candidate files",
        "",
        f"{'':2}{'path':<32} {'tokens':>6} {'bm25':>7} {'weight':>6} {'score':>6}  reason",
    ]
    for d in selection.decisions:
        mark = "+ " if d.selected else "- "
        lines.append(f"{mark}{d.path:<32} {d.tokens:>6} {d.bm25:>7.3f} {d.weight:>+6.2f} {d.score:>6.3f}  {d.reason}")
    return "\n".join(lines) + "\n"
