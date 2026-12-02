# Contributing

1. Open an issue first for anything beyond a small fix: the objective, how it
   will be verified, and what is out of scope.
2. Standard library only; Python 3.9 compatible; deterministic output.
3. New behaviour needs tests, including a negative case. Run:

   ```bash
   python -m unittest discover -s tests -v
   ```

4. If a change affects ranking or selection, include the before/after output
   of `python -m contextlab eval examples/library-app/eval-cases.json` in the
   pull request, and do not tune the example labels to improve the numbers.
5. Say whether an AI coding agent wrote any of the change and how you
   reviewed it. AI-assisted contributions are welcome; undisclosed ones are not.

Contributions are licensed under the [MIT License](LICENSE).
