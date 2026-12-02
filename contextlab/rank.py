"""Relevance ranking: BM25 over file contents and paths, plus manifest weights.

Score for a file, given a task description:

    relevance = BM25(task terms, content terms + path terms × PATH_BOOST)
    normalized = relevance / max relevance across candidates     (0..1)
    score = normalized + manifest weight                          (weight in -1..1)

Every component is kept so ``explain`` can show why a file ranked where it did.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Sequence

from .corpus import Document
from .text import terms

K1 = 1.2
B = 0.75
PATH_BOOST = 3  # a file named fees.py is strong evidence for a task about fees


@dataclass
class Ranked:
    doc: Document
    bm25: float
    normalized: float
    score: float
    matched_terms: List[str]


def _doc_terms(doc: Document, use_content: bool) -> List[str]:
    return (doc.terms if use_content else []) + doc.path_terms * PATH_BOOST


def rank(documents: Sequence[Document], task: str, use_content: bool = True, use_weights: bool = True) -> List[Ranked]:
    query = sorted(set(terms(task)))
    bags = [Counter(_doc_terms(d, use_content)) for d in documents]
    lengths = [sum(b.values()) for b in bags]
    n = len(documents)
    avg_len = (sum(lengths) / n) if n else 0.0
    df: Dict[str, int] = {t: sum(1 for b in bags if t in b) for t in query}

    raw = []
    for doc, bag, length in zip(documents, bags, lengths):
        score, matched = 0.0, []
        for term in query:
            tf = bag.get(term, 0)
            if not tf:
                continue
            matched.append(term)
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            norm = K1 * (1 - B + B * (length / avg_len if avg_len else 0))
            score += idf * tf * (K1 + 1) / (tf + norm)
        raw.append((doc, score, matched))

    top = max((s for _, s, _ in raw), default=0.0)
    ranked = []
    for doc, score, matched in raw:
        normalized = score / top if top > 0 else 0.0
        weight = doc.weight if use_weights else 0.0
        ranked.append(Ranked(doc, round(score, 4), round(normalized, 4), round(normalized + weight, 4), matched))
    # Deterministic order: score, then fewer tokens (cheaper), then path.
    ranked.sort(key=lambda r: (-r.score, r.doc.tokens, r.doc.path))
    return ranked
