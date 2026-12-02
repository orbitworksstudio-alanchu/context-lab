"""Collecting candidate files described by a manifest."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

from .manifest import Manifest
from .paths import first_match
from .text import approx_tokens, terms

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
MAX_BYTES = 1_000_000


@dataclass
class Document:
    path: str
    text: str
    sha256: str
    tokens: int
    terms: List[str]
    path_terms: List[str]
    pinned: bool = False
    weight: float = 0.0
    weight_pattern: str = ""


@dataclass
class Corpus:
    documents: List[Document]
    skipped: List[Dict[str, str]] = field(default_factory=list)

    def by_path(self) -> Dict[str, Document]:
        return {d.path: d for d in self.documents}


def _weight(path: str, weights: Tuple[Tuple[str, float], ...]) -> Tuple[float, str]:
    """First matching weight rule wins, like a .gitignore read top to bottom."""
    for pattern, weight in weights:
        if first_match(path, [pattern]):
            return weight, pattern
    return 0.0, ""


def collect(manifest: Manifest) -> Corpus:
    root = manifest.root
    documents: List[Document] = []
    skipped: List[Dict[str, str]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            rel = Path(dirpath, name).relative_to(root).as_posix()
            pinned = rel in manifest.pinned
            if not pinned and (not first_match(rel, manifest.include) or first_match(rel, manifest.exclude)):
                continue
            full = root / rel
            if full.is_symlink():
                skipped.append({"path": rel, "reason": "symlink"})
                continue
            data = full.read_bytes()
            if len(data) > MAX_BYTES or b"\x00" in data[:8192]:
                skipped.append({"path": rel, "reason": "binary or larger than 1 MB"})
                continue
            text = data.decode("utf-8", errors="replace")
            tokens = approx_tokens(text)
            if tokens > manifest.max_file_tokens and not pinned:
                skipped.append({"path": rel, "reason": f"{tokens} tokens exceeds max_file_tokens"})
                continue
            weight, pattern = _weight(rel, manifest.weights)
            documents.append(Document(
                path=rel, text=text, sha256=hashlib.sha256(data).hexdigest(), tokens=tokens,
                terms=terms(text), path_terms=terms(rel), pinned=pinned, weight=weight, weight_pattern=pattern,
            ))
    missing = sorted(set(manifest.pinned) - {d.path for d in documents})
    for rel in missing:
        skipped.append({"path": rel, "reason": "pinned file not found"})
    return Corpus(documents, skipped)
