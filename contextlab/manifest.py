"""Context manifests: the declared rules for what an agent may be shown.

A manifest is checked into the repository next to the code it describes, so
changes to "what the agent sees" are reviewed like any other change.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Tuple

from .paths import PathError, normalize_path, normalize_pattern

SCHEMA_VERSION = 1
_KEYS = {
    "schema_version", "name", "root", "include", "exclude", "pinned", "weights",
    "budget_tokens", "max_file_tokens", "min_relevance", "near_duplicate_threshold", "prompt",
}


class ManifestError(ValueError):
    def __init__(self, problems: List[str]):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


@dataclass(frozen=True)
class Manifest:
    name: str
    root: Path
    include: Tuple[str, ...]
    exclude: Tuple[str, ...]
    pinned: Tuple[str, ...]
    weights: Tuple[Tuple[str, float], ...]
    budget_tokens: int
    max_file_tokens: int
    min_relevance: float
    near_duplicate_threshold: float
    prompt: str
    sha256: str
    path: Path


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _patterns(data: dict, key: str, problems: List[str], required: bool) -> None:
    values = data.get(key, [] if not required else None)
    if not isinstance(values, list) or (required and not values) or not all(isinstance(v, str) for v in values):
        problems.append(f"{key} must be a {'non-empty ' if required else ''}list of glob patterns")
        return
    for value in values:
        try:
            normalize_pattern(value)
        except PathError as exc:
            problems.append(f"{key}: {exc}")


def validate(data: Any) -> List[str]:
    if not isinstance(data, dict):
        return ["manifest must be a JSON object"]
    problems: List[str] = []
    unknown = sorted(set(data) - _KEYS)
    if unknown:
        problems.append(f"unknown keys: {', '.join(unknown)}")
    if data.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema_version must be {SCHEMA_VERSION}")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        problems.append("name must be a non-empty string")
    if not isinstance(data.get("root", "."), str):
        problems.append("root must be a path relative to the manifest")
    _patterns(data, "include", problems, required=True)
    _patterns(data, "exclude", problems, required=False)
    pinned = data.get("pinned", [])
    if not isinstance(pinned, list):
        problems.append("pinned must be a list of paths")
    else:
        for value in pinned:
            try:
                normalize_path(value)
            except PathError as exc:
                problems.append(f"pinned: {exc}")
    weights = data.get("weights", [])
    if not isinstance(weights, list):
        problems.append("weights must be a list of {pattern, weight}")
    else:
        for index, item in enumerate(weights):
            if not isinstance(item, dict) or set(item) != {"pattern", "weight"} or not _number(item.get("weight")):
                problems.append(f"weights[{index}] must be exactly {{pattern, weight}} with a numeric weight")
                continue
            if not -1 <= item["weight"] <= 1:
                problems.append(f"weights[{index}].weight must be between -1 and 1")
            try:
                normalize_pattern(item["pattern"])
            except PathError as exc:
                problems.append(f"weights[{index}]: {exc}")
    budget = data.get("budget_tokens")
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 1:
        problems.append("budget_tokens must be a positive integer")
    max_file = data.get("max_file_tokens", 4000)
    if not isinstance(max_file, int) or isinstance(max_file, bool) or max_file < 1:
        problems.append("max_file_tokens must be a positive integer")
    for key, default in (("min_relevance", 0.05), ("near_duplicate_threshold", 0.8)):
        value = data.get(key, default)
        if not _number(value) or not 0 <= value <= 1:
            problems.append(f"{key} must be a number between 0 and 1")
    if "prompt" in data:
        try:
            normalize_path(data["prompt"])
        except PathError as exc:
            problems.append(f"prompt: {exc}")
    else:
        problems.append("prompt must name a versioned prompt template")
    return problems


def load(path: Path) -> Manifest:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
    except FileNotFoundError:
        raise ManifestError([f"manifest not found: {path}"]) from None
    except json.JSONDecodeError as exc:
        raise ManifestError([f"invalid JSON in {path.name}: {exc}"]) from None
    problems = validate(data)
    if problems:
        raise ManifestError(problems)
    root = (path.parent / data.get("root", ".")).resolve()
    if not root.is_dir():
        raise ManifestError([f"root directory does not exist: {data.get('root', '.')}"])
    return Manifest(
        name=data["name"].strip(),
        root=root,
        include=tuple(normalize_pattern(p) for p in data["include"]),
        exclude=tuple(normalize_pattern(p) for p in data.get("exclude", [])),
        pinned=tuple(normalize_path(p) for p in data.get("pinned", [])),
        weights=tuple((normalize_pattern(w["pattern"]), float(w["weight"])) for w in data.get("weights", [])),
        budget_tokens=data["budget_tokens"],
        max_file_tokens=data.get("max_file_tokens", 4000),
        min_relevance=float(data.get("min_relevance", 0.05)),
        near_duplicate_threshold=float(data.get("near_duplicate_threshold", 0.8)),
        prompt=normalize_path(data["prompt"]),
        sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        path=path,
    )
