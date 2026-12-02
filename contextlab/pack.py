"""Context packs: a versioned, reproducible record of exactly what an agent was given.

A pack lists every selected file with its content hash, the prompt template's
name, declared version and hash, the manifest hash and the task. Its id is a
hash of that content, so two packs with the same id gave the agent the same
input. ``diff`` explains how two packs differ.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

from . import __version__
from .corpus import Corpus
from .manifest import Manifest
from .prompt import PromptTemplate, render
from .select import Selection

PACK_VERSION = 1


def _fence(text: str) -> str:
    """A code fence longer than any backtick run inside the text."""
    longest, run = 0, 0
    for ch in text:
        run = run + 1 if ch == "`" else 0
        longest = max(longest, run)
    return "`" * max(3, longest + 1)


def context_block(selection: Selection, corpus: Corpus) -> str:
    docs = corpus.by_path()
    parts = []
    for decision in selection.selected:
        text = docs[decision.path].text
        fence = _fence(text)
        parts.append(f"### {decision.path}\n\n{fence}\n{text.rstrip()}\n{fence}\n")
    return "\n".join(parts)


def build(manifest: Manifest, corpus: Corpus, selection: Selection, template: PromptTemplate) -> Dict[str, Any]:
    docs = corpus.by_path()
    body: Dict[str, Any] = {
        "pack_version": PACK_VERSION,
        "tool_version": __version__,
        "project": manifest.name,
        "task": selection.task,
        "manifest_sha256": manifest.sha256,
        "prompt": {"name": template.name, "version": template.version, "sha256": template.sha256,
                   "path": template.path},
        "budget_tokens": selection.budget,
        "tokens_used": selection.tokens_used,
        "files": [{"path": d.path, "sha256": docs[d.path].sha256, "tokens": d.tokens,
                   "score": d.score, "reason": d.reason} for d in selection.selected],
        "excluded": [{"path": d.path, "reason": d.reason} for d in selection.decisions if not d.selected],
        "duplicates": [p.to_dict() for p in selection.duplicates],
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    body["id"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return body


def render_prompt(manifest: Manifest, corpus: Corpus, selection: Selection, template: PromptTemplate) -> str:
    return render(template, manifest.name, selection.task, context_block(selection, corpus))


def diff(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    old_files = {f["path"]: f for f in old["files"]}
    new_files = {f["path"]: f for f in new["files"]}
    warnings: List[str] = []
    op, np_ = old["prompt"], new["prompt"]
    if op["name"] == np_["name"] and op["sha256"] != np_["sha256"] and op["version"] == np_["version"]:
        warnings.append(f"prompt '{np_['name']}' changed but its version is still {np_['version']}: bump the version")
    if op["name"] == np_["name"] and np_["version"] < op["version"]:
        warnings.append(f"prompt '{np_['name']}' version went backwards ({op['version']} → {np_['version']})")
    if old["manifest_sha256"] != new["manifest_sha256"]:
        warnings.append("the manifest changed between these packs; selection rules are not the same")
    return {
        "from": old["id"], "to": new["id"], "identical": old["id"] == new["id"],
        "task_changed": old["task"] != new["task"],
        "prompt": {"from": f"{op['name']} v{op['version']}", "to": f"{np_['name']} v{np_['version']}",
                   "content_changed": op["sha256"] != np_["sha256"]},
        "files_added": sorted(set(new_files) - set(old_files)),
        "files_removed": sorted(set(old_files) - set(new_files)),
        "files_changed": sorted(p for p in set(old_files) & set(new_files)
                                if old_files[p]["sha256"] != new_files[p]["sha256"]),
        "tokens": {"from": old["tokens_used"], "to": new["tokens_used"]},
        "warnings": warnings,
    }


def diff_text(d: Dict[str, Any]) -> str:
    if d["identical"]:
        return f"packs are identical ({d['to'][:12]})\n"
    lines = [f"pack {d['from'][:12]} → {d['to'][:12]}",
             f"  prompt: {d['prompt']['from']} → {d['prompt']['to']}"
             + (" (content changed)" if d["prompt"]["content_changed"] else ""),
             f"  tokens: {d['tokens']['from']} → {d['tokens']['to']}"]
    if d["task_changed"]:
        lines.append("  task changed")
    lines += [f"  + {p}" for p in d["files_added"]]
    lines += [f"  - {p}" for p in d["files_removed"]]
    lines += [f"  ~ {p} (content changed)" for p in d["files_changed"]]
    lines += [f"  warning: {w}" for w in d["warnings"]]
    return "\n".join(lines) + "\n"
