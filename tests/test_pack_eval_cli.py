import io
import json
import re
import unittest
from contextlib import redirect_stderr, redirect_stdout

from helpers import EXAMPLE, REPO, ProjectCase

from contextlab.cli import build_parser, main
from contextlab.corpus import collect
from contextlab.evaluate import EvalError, STRATEGIES, evaluate, load_cases
from contextlab.manifest import load
from contextlab.pack import _fence, build, context_block, diff
from contextlab.prompt import load as load_prompt
from contextlab.select import select


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class PackTests(ProjectCase):
    def make_pack(self, task="invoice total billing"):
        manifest = load(self.root / "context.json")
        corpus = collect(manifest)
        selection = select(manifest, corpus, task)
        return build(manifest, corpus, selection, load_prompt(manifest.root, manifest.prompt))

    def setUp(self):
        super().setUp()
        self.manifest_path()

    def test_pack_is_reproducible(self):
        a, b = self.make_pack(), self.make_pack()
        self.assertEqual(a["id"], b["id"])
        paths = [f["path"] for f in a["files"]]
        self.assertEqual(paths[0], "README.md")  # pinned files come first
        self.assertIn("src/billing.py", paths)
        self.assertNotIn("src/shipping.py", paths)
        self.assertEqual(a["prompt"]["version"], 1)

    def test_diff_reports_file_and_prompt_changes(self):
        old = self.make_pack()
        self.write("src/billing.py", "def invoice_total(items):\n    return round(sum(i.price for i in items), 2)\n")
        self.write("prompt.md", (self.root / "prompt.md").read_text() + "Be careful.\n")
        new = self.make_pack()
        d = diff(old, new)
        self.assertEqual(d["files_changed"], ["src/billing.py"])
        self.assertTrue(d["prompt"]["content_changed"])
        self.assertTrue(any("bump the version" in w for w in d["warnings"]))
        self.assertTrue(diff(old, old)["identical"])

    def test_version_bump_clears_warning_and_regression_is_flagged(self):
        old = self.make_pack()
        self.write("prompt.md", (self.root / "prompt.md").read_text().replace("version: 1", "version: 2") + "More.\n")
        newer = self.make_pack()
        self.assertEqual(diff(old, newer)["warnings"], [])
        self.assertTrue(any("went backwards" in w for w in diff(newer, old)["warnings"]))

    def test_fence_survives_backticks_in_content(self):
        self.assertEqual(_fence("no ticks"), "```")
        self.assertEqual(_fence("has ```` four"), "`````")
        self.write("src/billing.py", "# billing invoice\ndoc = '```'\n")
        manifest = load(self.root / "context.json")
        corpus = collect(manifest)
        block = context_block(select(manifest, corpus, "billing invoice"), corpus)
        self.assertIn("````\n# billing invoice", block)


class EvalTests(unittest.TestCase):
    def test_example_evaluation(self):
        results = evaluate(EXAMPLE / "eval-cases.json")
        self.assertEqual(set(results["strategies"]), set(STRATEGIES))
        for name, r in results["strategies"].items():
            for key in ("precision", "recall", "f1", "budget_use"):
                self.assertTrue(0 <= r["mean"][key] <= 1, (name, key))
        manifest = results["strategies"]["manifest"]["mean"]
        baseline = results["strategies"]["baseline-path-order"]["mean"]
        self.assertGreater(manifest["f1"], baseline["f1"])
        self.assertEqual(manifest["duplicate_tokens"], 0)
        self.assertGreater(results["strategies"]["bm25-no-weights-no-dedupe"]["mean"]["duplicate_tokens"], 0)

    def test_evaluation_is_deterministic(self):
        self.assertEqual(evaluate(EXAMPLE / "eval-cases.json"), evaluate(EXAMPLE / "eval-cases.json"))


class EvalCaseValidationTests(ProjectCase):
    def test_bad_cases(self):
        self.manifest_path()
        bad = [
            ({"cases": []}, "manifest"),
            ({"manifest": "context.json", "cases": []}, "non-empty"),
            ({"manifest": "context.json", "cases": [{"id": "1", "task": "t"}]}, "exactly id, task and relevant"),
            ({"manifest": "context.json", "cases": [{"id": "1", "task": "t", "relevant": []}]}, "non-empty list"),
            ({"manifest": "context.json", "cases": [{"id": "1", "task": "t", "relevant": ["../x"]}]}, "'..'"),
            ({"manifest": "context.json", "cases": [{"id": "1", "task": "t", "relevant": ["a"]},
                                                    {"id": "1", "task": "t", "relevant": ["a"]}]}, "duplicate case id"),
        ]
        for data, fragment in bad:
            with self.subTest(fragment=fragment):
                path = self.write("cases.json", json.dumps(data))
                with self.assertRaises(EvalError) as ctx:
                    load_cases(path)
                self.assertIn(fragment, str(ctx.exception))

    def test_unknown_relevant_file(self):
        self.manifest_path()
        path = self.write("cases.json", json.dumps(
            {"manifest": "context.json", "cases": [{"id": "1", "task": "t", "relevant": ["src/nope.py"]}]}))
        with self.assertRaises(EvalError):
            evaluate(path)


class CliTests(ProjectCase):
    def setUp(self):
        super().setUp()
        self.m = self.manifest_path()

    def test_validate_explain_build_diff(self):
        self.assertEqual(run_cli("validate", self.m)[0], 0)
        code, out, _ = run_cli("explain", self.m, "--task", "invoice total")
        self.assertEqual(code, 0)
        self.assertIn("+ src/billing.py", out)
        pack1, prompt = self.root / "p1.json", self.root / "prompt.txt"
        code, out, _ = run_cli("build", self.m, "--task", "invoice total", "--out", pack1, "--prompt-out", prompt)
        self.assertEqual(code, 0)
        self.assertIn("### src/billing.py", prompt.read_text())
        self.assertEqual(run_cli("diff", pack1, pack1)[0], 0)
        self.write("prompt.md", (self.root / "prompt.md").read_text() + "Extra rule.\n")
        pack2 = self.root / "p2.json"
        run_cli("build", self.m, "--task", "invoice total", "--out", pack2)
        code, out, _ = run_cli("diff", pack1, pack2)
        self.assertEqual(code, 1)
        self.assertIn("bump the version", out)

    def test_dupes_exit_code(self):
        self.assertEqual(run_cli("dupes", self.m)[0], 0)
        self.write("src/copy.py", (self.root / "src/billing.py").read_text())
        code, out, _ = run_cli("dupes", self.m)
        self.assertEqual(code, 1)
        self.assertIn("exact", out)

    def test_input_errors_exit_3(self):
        self.assertEqual(run_cli("validate", self.root / "missing.json")[0], 3)
        self.assertEqual(run_cli("explain", self.m, "--task", " ")[0], 3)
        self.assertEqual(run_cli("diff", self.root / "a.json", self.root / "b.json")[0], 3)
        self.write("prompt.md", "no header")
        code, _, err = run_cli("validate", self.m)
        self.assertEqual(code, 3)
        self.assertIn("header", err)

    def test_eval_writes_report(self):
        out = self.root / "report" / "eval.md"
        code, text, _ = run_cli("eval", EXAMPLE / "eval-cases.json", "--out", out)
        self.assertEqual(code, 0)
        self.assertTrue(out.is_file() and out.with_suffix(".json").is_file())
        self.assertIn("| manifest |", text)


class DocumentationTests(unittest.TestCase):
    def test_documented_commands_exist_and_links_resolve(self):
        known = set(next(a for a in build_parser()._actions if a.dest == "command").choices)
        for doc in ["README.md", "AGENTS.md"]:
            path = REPO / doc
            text = path.read_text()
            used = set(re.findall(r"python -m contextlab ([a-z]+)", text))
            with self.subTest(doc=doc):
                self.assertTrue(used <= known, used - known)
            for target in re.findall(r"\]\(((?!https?://|#)[^)#\s]+)", text):
                with self.subTest(doc=doc, link=target):
                    self.assertTrue((path.parent / target).exists())


if __name__ == "__main__":
    unittest.main()
