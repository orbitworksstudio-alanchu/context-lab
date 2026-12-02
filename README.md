# context-lab

[![ci](https://github.com/orbitworksstudio-alanchu/context-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/orbitworksstudio-alanchu/context-lab/actions/workflows/ci.yml)

An experimental, deterministic toolkit for deciding **which files a coding
agent should see**, recording exactly what it was given, and measuring how
good that selection was.

No AI model or API key is needed: ranking is lexical (BM25), token counts are
a documented approximation, and every decision is explained.

## Why

What an agent is given matters as much as what it is asked. In practice that
input is usually assembled by hand or by an opaque retriever, is not recorded,
and is never evaluated. context-lab treats context as an engineering artifact:

| Concern | What context-lab does |
|---|---|
| **Context manifests** | A JSON file in the repository declares candidate files (include/exclude globs), files that must always be present (`pinned`), priority weights, a token budget and the prompt template. Changes to it are reviewed like code. |
| **File selection** | Candidates are collected per the manifest; binary, oversized and symlinked files are skipped *and reported*. |
| **Prioritization** | BM25 relevance to the task over file contents and paths (path terms count triple), normalized to 0–1, plus the manifest weight. Selection is greedy within the token budget. |
| **Duplicate detection** | Exact (content hash) and near duplicates (Jaccard similarity of 5-token shingles). A duplicate of an already-selected file is skipped. |
| **Prompt and context versioning** | Prompt templates declare a name and version; a **context pack** records the task, prompt version and hash, manifest hash and every selected file's hash. `diff` explains what changed and flags a prompt edited without a version bump. |
| **Transparent evaluation** | Labelled cases (task → files a person judged relevant) produce precision, recall, F1, budget use and duplicate tokens per strategy, compared with simple baselines. |

## Quick start

Requirements: Python 3.9+. Nothing to install; no git required.

```bash
git clone https://github.com/orbitworksstudio-alanchu/context-lab.git
cd context-lab
python -m contextlab explain examples/library-app/context.json \
  --task "Late fees for student members should be capped at half the normal maximum"
```

Real output (excerpt):

```text
Budget: 568/700 tokens used by 7 of 16 candidate files

  path                             tokens    bm25 weight  score  reason
+ README.md                            66   3.198  +0.00  0.355  pinned
+ docs/fees.md                         63   9.016  +0.00  1.000  ranked
- docs/fees-copy.md                    67   8.721  +0.00  0.967  near duplicate of docs/fees.md (0.906)
+ src/fees.py                         107   6.365  +0.15  0.856  ranked
+ tests/test_fees.py                  183   5.898  +0.10  0.754  ranked
+ src/members.py                       71   2.609  +0.15  0.439  ranked
+ CHANGELOG.md                         32   4.869  -0.20  0.340  ranked
- src/notifications.py                106   0.790  +0.15  0.238  below min_relevance (relevance 0.0876 < 0.1)
```

The example project in [`examples/library-app/`](examples/library-app/) is
**synthetic**: a small made-up library service with a deliberately copied doc
and a vendored duplicate module.

## Commands

```bash
python -m contextlab validate <manifest>                    # manifest + prompt template + candidates
python -m contextlab explain  <manifest> --task "..."       # ranking table with a reason per file
python -m contextlab build    <manifest> --task "..." --out pack.json [--prompt-out prompt.md]
python -m contextlab diff     <old-pack.json> <new-pack.json> [--json]
python -m contextlab dupes    <manifest> [--threshold 0.8]
python -m contextlab eval     <cases.json> [--out report.md]
```

Exit codes: `0` success; `1` a check found something (`dupes` found duplicates,
`diff` raised a warning); `3` invalid input.

## Evaluation on the example corpus

`python -m contextlab eval examples/library-app/eval-cases.json`, six labelled
cases, budget 700 tokens (real output):

| Strategy | Precision | Recall | F1 | Budget use | Duplicate tokens |
|---|---|---|---|---|---|
| manifest (BM25 + weights + dedupe) | 0.505 | 1.000 | 0.668 | 0.879 | 0 |
| bm25-no-weights-no-dedupe | 0.412 | 0.945 | 0.573 | 0.909 | 383 |
| path-names-only | 0.747 | 0.778 | 0.748 | 0.569 | 0 |
| baseline-path-order | 0.167 | 0.417 | 0.237 | 0.931 | 378 |

How to read this, honestly:

- The full manifest strategy found **every** labelled file (recall 1.0) and
  spent no tokens on duplicates. Removing weights and deduplication costs
  recall and wastes 383 tokens on duplicates.
- **Path names alone scored a higher F1** on this corpus. It is more precise
  because it ignores content, but it missed 22% of the relevant files. For an
  agent, a missed file is usually worse than an extra one, which is why the
  manifest strategy favours recall. That is a judgement, not a measured fact.
- Six cases on a sixteen-file synthetic project is a **regression test for
  the selection logic, not a benchmark.** The labels, the corpus and the
  manifest weights were written by the same author (an AI coding agent, see
  below), so they are not independent of each other.

Full report: [docs/sample-output/eval.md](docs/sample-output/eval.md).

## Versioning in practice

`build` writes a pack whose id is a hash of everything the agent receives.
Editing the prompt template without bumping its version is flagged
([real output](docs/sample-output/diff-unversioned-prompt-change.txt)):

```text
pack 6301099495c5 → 8314dadee29c
  prompt: implement-change v2 → implement-change v2 (content changed)
  tokens: 568 → 568
  warning: prompt 'implement-change' changed but its version is still 2: bump the version
```

See also the [pack JSON](docs/sample-output/pack-v2.json) and the
[rendered prompt](docs/sample-output/prompt-v2.md).

## Formats

**Manifest** ([example](examples/library-app/context.json)):

| Key | Meaning |
|---|---|
| `include` / `exclude` | Glob patterns relative to `root` (`*` within a directory, `**` across) |
| `pinned` | Paths always included, before ranking; an error if missing or over budget |
| `weights` | `[{pattern, weight}]`, first match wins, weight in −1..1; affects order only |
| `budget_tokens` | Maximum approximate tokens of selected files |
| `max_file_tokens` | Larger files are skipped (and reported) unless pinned |
| `min_relevance` | Minimum normalized BM25 relevance (0..1). Weights cannot lift a file over it |
| `near_duplicate_threshold` | Jaccard similarity at which two files count as duplicates |
| `prompt` | Path to a versioned prompt template |

**Prompt template**: a `---` header with `name` and `version`, then text with
`{project}`, `{task}` and `{context}` placeholders. Other braces are left alone.

**Evaluation cases** ([example](examples/library-app/eval-cases.json)):
`{"manifest": "...", "cases": [{"id", "task", "relevant": [paths]}]}`.

## Tests

```bash
python -m unittest discover -s tests -v
```

Results at publication (2026-12-02 UTC, Python 3.9.6 on macOS): **34 tests
passing**. CI runs them on Python 3.10–3.13.

## Limitations

- **Lexical relevance only.** BM25 misses synonyms and concepts that are not
  spelled out ("charge" vs "fee"). Embedding-based retrieval would help, at
  the cost of determinism and dependencies.
- **Approximate token counts.** Real tokenizers differ, often by 10–30% on
  code. Keep a margin below the model's real limit.
- **Greedy selection**, not optimal knapsack packing.
- **Pairwise near-duplicate detection** is O(n²) and capped at 2000 files.
- **Whole files only**; no chunking of large files into relevant sections.
- **Evaluation quality depends entirely on the labels**, and the included
  labels are synthetic.

Possible next steps: chunk-level selection, an optional embedding ranker
behind the same interface, and evaluation on real (public) repositories with
independently written labels.

## How this was built

Built through AI-assisted engineering. Alan Chu set the requirements (the six
capabilities above, deterministic, no paid APIs) and decided on publication.
The design, implementation, tests, synthetic corpus and evaluation labels were
written by Claude Code, an AI coding agent. Alan has not yet reviewed the
implementation line by line; the evidence for its behaviour is the test suite
and CI.

Related: [agentic-engineering](https://github.com/orbitworksstudio-alanchu/agentic-engineering)
(principle 2, context preparation) and
[agent-handoff](https://github.com/orbitworksstudio-alanchu/agent-handoff).

## License

[MIT](LICENSE)
