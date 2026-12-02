"""Command line: ``python -m contextlab <command>``.

Exit codes: 0 success, 1 a check found a problem (``dupes`` found duplicates,
``diff`` produced warnings), 3 invalid input.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .corpus import collect
from .dedupe import find_duplicates
from .evaluate import EvalError, evaluate, report_markdown
from .manifest import ManifestError, load
from .pack import build, diff, diff_text, render_prompt
from .prompt import PromptError, load as load_prompt
from .select import SelectionError, explain_table, select


def _write(path: str, text: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8")


def cmd_validate(args) -> int:
    manifest = load(Path(args.manifest))
    template = load_prompt(manifest.root, manifest.prompt)
    corpus = collect(manifest)
    print(f"OK manifest '{manifest.name}': {len(corpus.documents)} candidate files, "
          f"budget {manifest.budget_tokens} tokens, prompt {template.name} v{template.version}")
    for s in corpus.skipped:
        print(f"  skipped {s['path']}: {s['reason']}")
    return 0


def cmd_explain(args) -> int:
    manifest = load(Path(args.manifest))
    selection = select(manifest, collect(manifest), args.task)
    sys.stdout.write(explain_table(selection))
    return 0


def cmd_build(args) -> int:
    manifest = load(Path(args.manifest))
    template = load_prompt(manifest.root, manifest.prompt)
    corpus = collect(manifest)
    selection = select(manifest, corpus, args.task)
    pack = build(manifest, corpus, selection, template)
    _write(args.out, json.dumps(pack, indent=2) + "\n")
    if args.prompt_out:
        _write(args.prompt_out, render_prompt(manifest, corpus, selection, template))
    print(f"pack {pack['id'][:12]}: {len(pack['files'])} files, {pack['tokens_used']}/{pack['budget_tokens']} tokens, "
          f"prompt {template.name} v{template.version} -> {args.out}")
    return 0


def cmd_dupes(args) -> int:
    manifest = load(Path(args.manifest))
    pairs = find_duplicates(collect(manifest).documents, args.threshold or manifest.near_duplicate_threshold)
    for p in pairs:
        print(f"{p.kind:<5} {p.similarity:.3f}  {p.a}  ~  {p.b}")
    print(f"{len(pairs)} duplicate pair(s)")
    return 1 if pairs else 0


def cmd_diff(args) -> int:
    packs = []
    for name in (args.old, args.new):
        try:
            packs.append(json.loads(Path(name).read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as exc:
            raise PromptError(f"cannot read pack {name}: {exc}") from None
    d = diff(*packs)
    sys.stdout.write(json.dumps(d, indent=2) + "\n" if args.json else diff_text(d))
    return 1 if d["warnings"] else 0


def cmd_eval(args) -> int:
    results = evaluate(Path(args.cases))
    text = report_markdown(results)
    if args.out:
        _write(args.out, text)
        _write(str(Path(args.out).with_suffix(".json")), json.dumps(results, indent=2) + "\n")
    sys.stdout.write(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m contextlab",
                                     description="Select, version and evaluate context for coding agents.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("validate", help="check a manifest and its prompt template")
    p.add_argument("manifest")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("explain", help="show how every candidate file was ranked and why it was kept or dropped")
    p.add_argument("manifest")
    p.add_argument("--task", required=True)
    p.set_defaults(func=cmd_explain)

    p = sub.add_parser("build", help="build a versioned context pack (and optionally the rendered prompt)")
    p.add_argument("manifest")
    p.add_argument("--task", required=True)
    p.add_argument("--out", required=True, help="pack JSON path")
    p.add_argument("--prompt-out", help="write the rendered prompt here")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("dupes", help="report exact and near-duplicate files")
    p.add_argument("manifest")
    p.add_argument("--threshold", type=float, help="override near_duplicate_threshold")
    p.set_defaults(func=cmd_dupes)

    p = sub.add_parser("diff", help="compare two context packs")
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("eval", help="evaluate selection strategies against labelled cases")
    p.add_argument("cases")
    p.add_argument("--out", help="write the Markdown report here (and .json next to it)")
    p.set_defaults(func=cmd_eval)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ManifestError as exc:
        print("invalid manifest:", file=sys.stderr)
        for problem in exc.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 3
    except (PromptError, SelectionError, EvalError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3
