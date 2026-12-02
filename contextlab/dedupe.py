"""Duplicate detection: exact (same content hash) and near (shingle Jaccard).

Duplicated context wastes budget and can over-weight one version of the truth.
Typical sources: vendored copies, copied docs, generated files checked in.

Near-duplicate detection compares every pair, O(n²). That is fine for the
hundreds of files a context manifest usually covers, not for a monorepo.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

from .corpus import Document
from .text import jaccard, shingles

MAX_PAIRWISE = 2000


@dataclass(frozen=True)
class DuplicatePair:
    a: str
    b: str
    kind: str          # "exact" or "near"
    similarity: float

    def to_dict(self) -> Dict[str, object]:
        return {"a": self.a, "b": self.b, "kind": self.kind, "similarity": self.similarity}


def find_duplicates(documents: Sequence[Document], threshold: float) -> List[DuplicatePair]:
    if len(documents) > MAX_PAIRWISE:
        raise ValueError(f"near-duplicate detection is limited to {MAX_PAIRWISE} files; narrow the manifest")
    docs = sorted(documents, key=lambda d: d.path)
    sets = {d.path: shingles(d.text) for d in docs}
    pairs = []
    for i, a in enumerate(docs):
        for b in docs[i + 1:]:
            if a.sha256 == b.sha256:
                pairs.append(DuplicatePair(a.path, b.path, "exact", 1.0))
                continue
            sim = jaccard(sets[a.path], sets[b.path])
            if sim >= threshold:
                pairs.append(DuplicatePair(a.path, b.path, "near", round(sim, 3)))
    return pairs


def duplicate_index(pairs: Sequence[DuplicatePair]) -> Dict[str, List[DuplicatePair]]:
    index: Dict[str, List[DuplicatePair]] = {}
    for pair in pairs:
        index.setdefault(pair.a, []).append(pair)
        index.setdefault(pair.b, []).append(pair)
    return index
