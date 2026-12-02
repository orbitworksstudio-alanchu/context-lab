"""Transparent evaluation of selection strategies against labelled cases.

An evaluation case is a task plus the set of files a person judged relevant to
it. For each strategy and case the selection is compared with that set:

* precision  = relevant selected / selected (excluding pinned files)
* recall     = relevant selected / relevant
* F1         = harmonic mean of the two
* budget use = tokens selected / budget
* duplicate tokens = tokens spent on files that duplicate another selected file

Pinned files are excluded from precision and recall: they are included by
policy, not chosen, so counting them would reward or punish the ranker for a
decision it did not make.

The numbers describe *this* corpus and *these* labels only. On a small
synthetic corpus they are a regression test for the selection logic, not a
benchmark.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from .corpus import collect
from .dedupe import find_duplicates
from .manifest import load as load_manifest
from .paths import PathError, normalize_path
from .select import select

STRATEGIES = {
    "manifest": dict(use_content=True, use_weights=True, dedupe=True),
    "bm25-no-weights-no-dedupe": dict(use_content=True, use_weights=False, dedupe=False),
    "path-names-only": dict(use_content=False, use_weights=True, dedupe=True),
    "baseline-path-order": dict(use_content=False, use_weights=False, dedupe=False, ordering="path"),
}


class EvalError(ValueError):
    pass


def load_cases(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise EvalError(f"invalid JSON: {exc}") from None
    if not isinstance(data, dict) or not isinstance(data.get("manifest"), str):
        raise EvalError("cases file must be an object with a 'manifest' path")
    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        raise EvalError("cases must be a non-empty list")
    seen = set()
    for index, case in enumerate(cases):
        if not isinstance(case, dict) or set(case) != {"id", "task", "relevant"}:
            raise EvalError(f"cases[{index}] must have exactly id, task and relevant")
        if case["id"] in seen:
            raise EvalError(f"duplicate case id {case['id']}")
        seen.add(case["id"])
        if not isinstance(case["relevant"], list) or not case["relevant"]:
            raise EvalError(f"case {case['id']}: relevant must be a non-empty list of paths")
        try:
            case["relevant"] = [normalize_path(p) for p in case["relevant"]]
        except PathError as exc:
            raise EvalError(f"case {case['id']}: {exc}") from None
    return data


def _metrics(selected: List[str], tokens: Dict[str, int], pinned: set, relevant: set,
             duplicate_tokens: int, budget: int) -> Dict[str, float]:
    chosen = [p for p in selected if p not in pinned]
    hits = len([p for p in chosen if p in relevant])
    precision = hits / len(chosen) if chosen else 0.0
    recall = hits / len(relevant - pinned) if relevant - pinned else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    used = sum(tokens[p] for p in selected)
    return {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3),
            "budget_use": round(used / budget, 3), "duplicate_tokens": duplicate_tokens}


def evaluate(cases_path: Path) -> Dict[str, Any]:
    cases_path = Path(cases_path)
    data = load_cases(cases_path)
    manifest = load_manifest(cases_path.parent / data["manifest"])
    corpus = collect(manifest)
    known = {d.path for d in corpus.documents}
    for case in data["cases"]:
        unknown = sorted(set(case["relevant"]) - known)
        if unknown:
            raise EvalError(f"case {case['id']}: relevant files are not candidates: {', '.join(unknown)}")
    tokens = {d.path: d.tokens for d in corpus.documents}
    pinned = {d.path for d in corpus.documents if d.pinned}
    # Duplicates are a property of the corpus; measure them the same way for every strategy.
    pairs = find_duplicates(corpus.documents, manifest.near_duplicate_threshold)

    results: Dict[str, Any] = {"manifest": manifest.name, "budget_tokens": manifest.budget_tokens,
                               "strategies": {}, "cases": [c["id"] for c in data["cases"]]}
    for name, options in STRATEGIES.items():
        per_case = []
        for case in data["cases"]:
            selection = select(manifest, corpus, case["task"], **options)
            chosen = [d.path for d in selection.selected]
            chosen_set = set(chosen)
            dup_tokens = sum(min(tokens[p.a], tokens[p.b]) for p in pairs if p.a in chosen_set and p.b in chosen_set)
            m = _metrics(chosen, tokens, pinned, set(case["relevant"]), dup_tokens, manifest.budget_tokens)
            m.update(id=case["id"], selected=chosen,
                     missed=sorted(set(case["relevant"]) - chosen_set - pinned))
            per_case.append(m)
        n = len(per_case)
        mean = {k: round(sum(c[k] for c in per_case) / n, 3) for k in ("precision", "recall", "f1", "budget_use")}
        mean["duplicate_tokens"] = sum(c["duplicate_tokens"] for c in per_case)
        results["strategies"][name] = {"mean": mean, "cases": per_case}
    return results


def report_markdown(results: Dict[str, Any]) -> str:
    lines = [
        f"# Context selection evaluation: {results['manifest']}",
        "",
        f"{len(results['cases'])} labelled cases, budget {results['budget_tokens']} tokens. "
        "Means across cases; pinned files excluded from precision and recall.",
        "",
        "| Strategy | Precision | Recall | F1 | Budget use | Duplicate tokens |",
        "|---|---|---|---|---|---|",
    ]
    for name, r in results["strategies"].items():
        m = r["mean"]
        lines.append(f"| {name} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | "
                     f"{m['budget_use']:.3f} | {m['duplicate_tokens']} |")
    lines += ["", "## Per case (strategy: manifest)", "", "| Case | Precision | Recall | Missed |", "|---|---|---|---|"]
    for c in results["strategies"]["manifest"]["cases"]:
        lines.append(f"| {c['id']} | {c['precision']:.3f} | {c['recall']:.3f} | {', '.join(c['missed']) or '-'} |")
    return "\n".join(lines) + "\n"
