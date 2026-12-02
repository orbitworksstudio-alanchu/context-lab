# AGENTS.md

Instructions for AI coding agents working on this repository. General
principles: [agentic-engineering/AGENTS.md](https://github.com/orbitworksstudio-alanchu/agentic-engineering/blob/main/AGENTS.md).

## Environment

Python 3.9+, standard library only. No network, credentials or AI services.

## Commands

| Purpose | Command |
|---|---|
| Tests | `python -m unittest discover -s tests -v` |
| Try the example | `python -m contextlab explain examples/library-app/context.json --task "..."` |
| Evaluation | `python -m contextlab eval examples/library-app/eval-cases.json` |

## Rules for changes

- **Determinism is a requirement.** Same inputs must give byte-identical packs
  and reports. No randomness, clocks or dict-order dependence in output.
- **Every exclusion has a reason.** A file that is not selected must say why.
- **Do not tune the evaluation labels** (`examples/library-app/eval-cases.json`)
  to make a strategy look better. Label changes need a stated reason that is
  independent of the scores.
- **Do not overstate results.** README numbers must come from an actual run,
  and the limitations section must stay accurate.
- The pack and manifest formats are versioned (`pack_version`,
  `schema_version`). Changing their meaning needs a version bump.
- Update README.md in the same change as behaviour; `tests/` checks that
  documented commands and links exist.
