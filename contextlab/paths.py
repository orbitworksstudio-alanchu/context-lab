"""Repository-relative path handling and glob matching.

Every path the harness reasons about is POSIX-style and relative to the
repository root. Absolute paths and ``..`` segments are rejected, so a contract
cannot grant access to anything outside the repository.

Glob syntax (deliberately small):

* ``*``   matches any characters except ``/``
* ``?``   matches one character except ``/``
* ``**``  matches any characters including ``/`` (any depth)
* ``**/`` matches zero or more whole directories

A pattern without wildcards matches exactly one path. To cover a directory's
contents write ``dir/**``.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterable, Optional


class PathError(ValueError):
    """A path or pattern is not a safe repository-relative path."""


def _split_safe(value: str, kind: str) -> list:
    if not isinstance(value, str) or not value.strip():
        raise PathError(f"{kind} must be a non-empty string")
    text = value.replace("\\", "/")
    if text.startswith("/") or re.match(r"^[A-Za-z]:", text):
        raise PathError(f"absolute {kind}s are not allowed: {value!r}")
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts):
        raise PathError(f"'..' segments are not allowed in a {kind}: {value!r}")
    if not parts:
        raise PathError(f"{kind} resolves to the repository root: {value!r}")
    return parts


def normalize_path(value: str) -> str:
    """Return a normalized repository-relative path or raise PathError."""
    return "/".join(_split_safe(value, "path"))


def normalize_pattern(value: str) -> str:
    """Return a normalized glob pattern or raise PathError."""
    return "/".join(_split_safe(value, "pattern"))


@lru_cache(maxsize=1024)
def _compile(pattern: str) -> "re.Pattern[str]":
    out = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:[^/]+/)*")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def matches(path: str, pattern: str) -> bool:
    """True if the normalized ``path`` matches the glob ``pattern``."""
    return _compile(normalize_pattern(pattern)).match(normalize_path(path)) is not None


def first_match(path: str, patterns: Iterable[str]) -> Optional[str]:
    """Return the first pattern that matches ``path``, or None."""
    for pattern in patterns:
        if matches(path, pattern):
            return pattern
    return None
