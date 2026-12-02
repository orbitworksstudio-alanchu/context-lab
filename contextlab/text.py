"""Text utilities: approximate token counts, retrieval terms and similarity.

``approx_tokens`` is a transparent stand-in for a model tokenizer: it counts
identifier-like words, numbers and individual punctuation characters. Real
tokenizers differ (often by 10-30% on code), so budgets should keep a margin.
The point is a count that is deterministic, explainable and free.
"""

from __future__ import annotations

import re
from typing import FrozenSet, List, Set

_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+|[^\sA-Za-z0-9_]")
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*")
_CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")

STOPWORDS: FrozenSet[str] = frozenset("""
a an and are as at be but by for from has have if in into is it its of on or
self that the their then there these this to was were when where which while
with will def return import none true false class not
""".split())


def approx_tokens(text: str) -> int:
    return len(_TOKEN.findall(text))


def _normalize(word: str) -> str:
    word = word.lower()
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def terms(text: str) -> List[str]:
    """Retrieval terms: identifiers split on snake_case and camelCase, lower-cased,
    lightly singularized, stopwords and one-letter terms removed."""
    out = []
    for word in _WORD.findall(text.replace("_", " ")):
        for part in _CAMEL.findall(word) or [word]:
            term = _normalize(part)
            if len(term) > 1 and term not in STOPWORDS:
                out.append(term)
    return out


def shingles(text: str, size: int = 5) -> Set[str]:
    """Overlapping word n-grams over whitespace-normalized lower-case tokens."""
    tokens = [t.lower() for t in _TOKEN.findall(text)]
    if len(tokens) < size:
        return {" ".join(tokens)} if tokens else set()
    return {" ".join(tokens[i:i + size]) for i in range(len(tokens) - size + 1)}


def jaccard(a: Set[str], b: Set[str]) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)
