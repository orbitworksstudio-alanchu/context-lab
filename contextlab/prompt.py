"""Versioned prompt templates.

A template is a text file with a small header::

    ---
    name: implement-change
    version: 3
    ---
    You are working on {project}. Task: {task}
    ...
    {context}

The header version is the *declared* version; the SHA-256 of the file is the
*actual* identity. ``contextlab diff`` flags a template whose content changed
while its declared version did not, which is the usual way prompt changes slip
through unnoticed.

Only the placeholders ``{project}``, ``{task}`` and ``{context}`` are
substituted. Other braces are left alone, so templates may contain code.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

PLACEHOLDERS = ("{project}", "{task}", "{context}")
_HEADER = re.compile(r"\A---\n(?P<header>.*?)\n---\n", re.DOTALL)
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class PromptError(ValueError):
    pass


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    version: int
    body: str
    sha256: str
    path: str


def parse(text: str, path: str = "<prompt>") -> PromptTemplate:
    text = text.replace("\r\n", "\n")
    match = _HEADER.match(text)
    if not match:
        raise PromptError(f"{path}: missing '---' header with name and version")
    fields = {}
    for line in match.group("header").splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            raise PromptError(f"{path}: header line must be 'key: value': {line!r}")
        fields[key.strip()] = value.strip()
    if set(fields) != {"name", "version"}:
        raise PromptError(f"{path}: header must contain exactly 'name' and 'version'")
    if not _NAME.match(fields["name"]):
        raise PromptError(f"{path}: name must be lower-case letters, digits and dashes")
    if not fields["version"].isdigit() or int(fields["version"]) < 1:
        raise PromptError(f"{path}: version must be a positive integer")
    body = text[match.end():]
    if "{context}" not in body or "{task}" not in body:
        raise PromptError(f"{path}: template must contain {{task}} and {{context}}")
    return PromptTemplate(
        name=fields["name"], version=int(fields["version"]), body=body,
        sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(), path=path,
    )


def load(root: Path, rel: str) -> PromptTemplate:
    path = Path(root) / rel
    if not path.is_file():
        raise PromptError(f"prompt template not found: {rel}")
    return parse(path.read_text(encoding="utf-8"), rel)


def render(template: PromptTemplate, project: str, task: str, context: str) -> str:
    out = template.body
    for placeholder, value in (("{project}", project), ("{task}", task), ("{context}", context)):
        out = out.replace(placeholder, value)
    return out
