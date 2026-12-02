import json
import unittest

from helpers import EXAMPLE, PROMPT, ProjectCase, manifest_dict

from contextlab.corpus import collect
from contextlab.dedupe import find_duplicates
from contextlab.manifest import ManifestError, load, validate
from contextlab.prompt import PromptError, parse, render
from contextlab.rank import rank
from contextlab.select import SelectionError, select
from contextlab.text import approx_tokens, jaccard, shingles, terms


class TextTests(unittest.TestCase):
    def test_terms_split_identifiers_and_drop_noise(self):
        self.assertEqual(terms("lateFeeCents = calc_late_fees(the_loan)"),
                         ["late", "fee", "cent", "calc", "late", "fee", "loan"])
        self.assertEqual(terms("HTTPServer libraries"), ["http", "server", "library"])
        self.assertEqual(terms("a I x"), [])

    def test_approx_tokens_is_deterministic(self):
        self.assertEqual(approx_tokens("def f(x): return x + 1"), 10)  # def f ( x ) : return x + 1
        self.assertEqual(approx_tokens(""), 0)

    def test_shingles_and_jaccard(self):
        a = shingles("one two three four five six")
        self.assertEqual(len(a), 2)
        self.assertEqual(jaccard(a, a), 1.0)
        self.assertEqual(jaccard(set(), set()), 1.0)
        self.assertEqual(shingles("short text"), {"short text"})
        self.assertLess(jaccard(shingles("alpha beta gamma delta epsilon"), shingles("zeta eta theta iota kappa")), 0.01)


class ManifestTests(ProjectCase):
    def test_valid_manifest_loads(self):
        m = load(self.manifest_path())
        self.assertEqual((m.name, m.budget_tokens, m.pinned), ("mini", 400, ("README.md",)))
        self.assertEqual(len(m.sha256), 64)

    def test_problems_are_collected(self):
        cases = [
            (dict(schema_version=2), "schema_version"),
            (dict(include=[]), "include must be a non-empty"),
            (dict(include=["../x/**"]), "'..'"),
            (dict(pinned=["/etc/passwd"]), "absolute"),
            (dict(weights=[{"pattern": "src/**", "weight": 3}]), "between -1 and 1"),
            (dict(weights=[{"pattern": "src/**"}]), "numeric weight"),
            (dict(budget_tokens=0), "budget_tokens"),
            (dict(budget_tokens=True), "budget_tokens"),
            (dict(min_relevance=2), "min_relevance"),
            (dict(surprise=1), "unknown keys: surprise"),
        ]
        for overrides, fragment in cases:
            with self.subTest(fragment=fragment):
                problems = validate(manifest_dict(**overrides))
                self.assertTrue(any(fragment in p for p in problems), problems)
        data = manifest_dict()
        del data["prompt"]
        self.assertTrue(any("prompt" in p for p in validate(data)))

    def test_load_errors(self):
        with self.assertRaises(ManifestError):
            load(self.root / "missing.json")
        self.write("bad.json", "{")
        with self.assertRaises(ManifestError):
            load(self.root / "bad.json")
        with self.assertRaises(ManifestError):
            load(self.manifest_path(root="no-such-dir"))


class CorpusTests(ProjectCase):
    def test_include_exclude_pinned_and_skips(self):
        self.write("other/notes.txt", "not included")
        self.write("src/big.py", "x = 1\n" * 2000)
        (self.root / "src" / "blob.bin").write_bytes(b"\x00\x01\x02")
        corpus = collect(load(self.manifest_path(exclude=["docs/**"], max_file_tokens=500)))
        paths = [d.path for d in corpus.documents]
        self.assertEqual(paths, ["README.md", "src/billing.py", "src/shipping.py"])
        reasons = {s["path"]: s["reason"] for s in corpus.skipped}
        self.assertIn("exceeds max_file_tokens", reasons["src/big.py"])
        self.assertIn("binary", reasons["src/blob.bin"])

    def test_first_matching_weight_wins(self):
        weights = [{"pattern": "src/shipping.py", "weight": -0.5}, {"pattern": "src/**", "weight": 0.2}]
        docs = collect(load(self.manifest_path(weights=weights))).by_path()
        self.assertEqual(docs["src/shipping.py"].weight, -0.5)
        self.assertEqual(docs["src/billing.py"].weight, 0.2)


class RankAndSelectTests(ProjectCase):
    def setUpManifest(self, **overrides):
        self.manifest = load(self.manifest_path(**overrides))
        self.corpus = collect(self.manifest)

    def test_relevant_files_rank_first(self):
        self.setUpManifest()
        ranked = rank(self.corpus.documents, "fix the invoice total for billing")
        self.assertEqual(ranked[0].doc.path, "src/billing.py")
        self.assertIn("invoice", ranked[0].matched_terms)
        self.assertEqual(ranked[0].normalized, 1.0)

    def test_ranking_is_deterministic(self):
        self.setUpManifest()
        a = [r.doc.path for r in rank(self.corpus.documents, "billing invoice")]
        b = [r.doc.path for r in rank(list(reversed(self.corpus.documents)), "billing invoice")]
        self.assertEqual(a, b)

    def test_selection_reasons(self):
        self.setUpManifest()
        selection = select(self.manifest, self.corpus, "invoice total billing")
        reasons = {d.path: d.reason for d in selection.decisions}
        self.assertEqual(reasons["README.md"], "pinned")
        self.assertEqual(reasons["src/billing.py"], "ranked")
        self.assertIn("below min_relevance", reasons["src/shipping.py"])
        self.assertLessEqual(selection.tokens_used, selection.budget)

    def test_weight_cannot_make_irrelevant_file_relevant(self):
        self.setUpManifest(weights=[{"pattern": "src/shipping.py", "weight": 1.0}])
        selection = select(self.manifest, self.corpus, "invoice total")
        reasons = {d.path: d.reason for d in selection.decisions}
        self.assertIn("below min_relevance", reasons["src/shipping.py"])

    def test_budget_is_respected_and_smaller_files_can_still_fit(self):
        self.write("src/billing_notes.py", "# billing invoice notes\n" + "x = 'billing'\n" * 60)
        self.setUpManifest(budget_tokens=120)
        selection = select(self.manifest, self.corpus, "billing invoice")
        self.assertLessEqual(selection.tokens_used, 120)
        reasons = {d.path: d.reason for d in selection.decisions}
        self.assertIn("does not fit", reasons["src/billing_notes.py"])
        self.assertTrue(reasons["src/billing.py"] == "ranked")

    def test_duplicates_are_skipped(self):
        self.write("src/billing_copy.py", (self.root / "src/billing.py").read_text())
        self.setUpManifest()
        selection = select(self.manifest, self.corpus, "invoice total billing")
        reasons = {d.path: d.reason for d in selection.decisions}
        dup = [p for p in ("src/billing.py", "src/billing_copy.py") if "duplicate" in reasons[p]]
        self.assertEqual(len(dup), 1)
        self.assertIn("exact duplicate", reasons[dup[0]])

    def test_pinned_errors(self):
        self.setUpManifest(budget_tokens=3)
        with self.assertRaises(SelectionError):
            select(self.manifest, self.corpus, "billing")
        self.setUpManifest(pinned=["MISSING.md"])
        with self.assertRaises(SelectionError):
            select(self.manifest, self.corpus, "billing")

    def test_empty_task_rejected(self):
        self.setUpManifest()
        with self.assertRaises(SelectionError):
            select(self.manifest, self.corpus, "   ")


class DedupeTests(ProjectCase):
    def test_exact_and_near(self):
        text = "Loans are due after twenty one days and late fees apply daily up to a cap.\n"
        self.write("docs/a.md", text)
        self.write("docs/b.md", text)
        self.write("docs/c.md", text.replace("cap.", "cap (draft)."))
        corpus = collect(load(self.manifest_path()))
        pairs = {(p.a, p.b): p for p in find_duplicates(corpus.documents, 0.7)}
        self.assertEqual(pairs[("docs/a.md", "docs/b.md")].kind, "exact")
        self.assertEqual(pairs[("docs/a.md", "docs/c.md")].kind, "near")
        self.assertNotIn(("docs/billing.md", "src/billing.py"), pairs)


class PromptTests(unittest.TestCase):
    def test_parse_and_render(self):
        t = parse(PROMPT)
        self.assertEqual((t.name, t.version), ("test-prompt", 1))
        out = render(t, "mini", "do it", "CTX")
        self.assertIn("Project mini. Task: do it", out)
        self.assertIn("CTX", out)

    def test_other_braces_are_left_alone(self):
        t = parse(PROMPT + "Example: {'a': 1} and {unknown}\n")
        self.assertIn("{'a': 1} and {unknown}", render(t, "p", "t", "c"))

    def test_invalid_templates(self):
        cases = [
            ("no header {task} {context}", "missing '---' header"),
            ("---\nname: x\n---\n{task}{context}", "exactly 'name' and 'version'"),
            ("---\nname: X Y\nversion: 1\n---\n{task}{context}", "name must be"),
            ("---\nname: x\nversion: 0\n---\n{task}{context}", "positive integer"),
            ("---\nname: x\nversion: 1\n---\nno placeholders", "{task} and {context}"),
            ("---\nname x\nversion: 1\n---\n{task}{context}", "key: value"),
        ]
        for text, fragment in cases:
            with self.subTest(fragment=fragment):
                with self.assertRaises(PromptError) as ctx:
                    parse(text)
                self.assertIn(fragment, str(ctx.exception))


class ExampleTests(unittest.TestCase):
    def test_example_manifest_and_cases_are_consistent(self):
        manifest = load(EXAMPLE / "context.json")
        corpus = collect(manifest)
        known = {d.path for d in corpus.documents}
        cases = json.loads((EXAMPLE / "eval-cases.json").read_text())["cases"]
        for case in cases:
            self.assertTrue(set(case["relevant"]) <= known, case["id"])


if __name__ == "__main__":
    unittest.main()
