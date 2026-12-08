from copy import deepcopy
import contextlib
import io
import json
from pathlib import Path
import unittest
import tempfile
from unittest.mock import patch

from .public_semantic_boundary import admitted, run
from .public_semantic_verifier import INT_DOMAIN, STRINGS_DOMAIN, verify


class PublicSemanticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[2]/"qualification/cell-continuation-20261208/public-semantic-v1/PROTOCOL.json"
        cls.rows = json.loads(path.read_text())["cases"]

    def test_prefrozen_good_and_unknown_syntax_with_no_candidate_execution(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            results = [verify(row["public"], row["domain"]) for row in self.rows]
        self.assertEqual(output.getvalue(), "")
        self.assertEqual([r["status"] for r in results], [r["expected_verdict"] for r in self.rows])
        self.assertTrue(all(r["qualified_risk"] is None and not r["native_authority"] for r in results))

    def test_exact_argument_guard_excludes_bool_and_subclasses(self):
        class Integer(int):
            pass
        class String(str):
            pass
        class List(list):
            pass
        for value in (True, Integer(1), 1.0, "1"):
            self.assertFalse(admitted(INT_DOMAIN, [value]))
        for value in (List(["a"]), [String("a")], [1], "a"):
            self.assertFalse(admitted(STRINGS_DOMAIN, [value]))
        self.assertTrue(admitted(INT_DOMAIN, [10**100]))
        self.assertTrue(admitted(STRINGS_DOMAIN, [["", "π🙂"]]))

    def test_definition_effects_and_extra_statements_are_unknown(self):
        good = self.rows[0]["public"]
        sources = [good["source"].replace("solve(x)", "solve(x=print('DEFAULT'))"),
                   "@print('DECORATOR')\n"+good["source"],
                   good["source"].replace("solve(x)", "solve(x: print('ANNOTATION'))"),
                   "print('EXTRA')\n"+good["source"],
                   good["source"].replace("return", "pass\n    return"),
                   good["source"].replace("solve(x)", "solve(x, /)"),
                   good["source"].replace("solve(x)", "solve(x) -> print('RETURN')")]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            for source in sources:
                self.assertEqual(verify(dict(good, source=source), INT_DOMAIN)["status"], "UNKNOWN")
        self.assertEqual(out.getvalue(), "")

    def test_alpha_binds_names_but_does_not_change_literals_or_builtins(self):
        good = self.rows[10]["public"]
        mutated = dict(good, source=good["source"].replace('"s"', '"item"'))
        self.assertEqual(verify(mutated, STRINGS_DOMAIN)["status"], "UNKNOWN")
        affine = self.rows[0]["public"]
        for name in ("min", "max"):
            changed = affine["source"].replace("solve(x)", f"solve({name})").replace("3 * x", f"3 * {name}")
            self.assertEqual(verify(dict(affine, source=changed), INT_DOMAIN)["status"], "UNKNOWN")

    def test_invalid_domains_fields_and_unordered_clamp_do_not_prove(self):
        good = self.rows[0]["public"]
        for domain in ({}, dict(INT_DOMAIN, hidden_tests=[[0]]), dict(schema=INT_DOMAIN["schema"], argument=dict(type="int"))):
            self.assertEqual(verify(good, domain)["status"], "UNKNOWN")
        self.assertEqual(verify(dict(good, goal_error=False), INT_DOMAIN)["status"], "UNKNOWN")
        bad = dict(good, specification=good["specification"].replace("[-7, 3]", "[4, 3]"))
        self.assertEqual(verify(bad, INT_DOMAIN)["status"], "UNKNOWN")

    def test_extra_call_keywords_comprehension_filters_and_wrong_else_are_unknown(self):
        good = self.rows[7]["public"]
        for source in (good["source"].replace('startswith("π🙂")', 'startswith("π🙂", 1)'),
                       good["source"].replace("for s in items]", "for s in items if s]"),
                       good["source"].replace("else s for", "else 'x' for"),
                       good["source"].replace("s[2:]", "s[2::2]")):
            self.assertEqual(verify(dict(good, source=source), STRINGS_DOMAIN)["status"], "UNKNOWN")

    def test_dispatch_failures_keep_unknown_actual_counts_and_all_receipts(self):
        protocol = Path(__file__).resolve().parents[2]/"qualification/cell-continuation-20261208/public-semantic-v1/PROTOCOL.json"
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)/"failed"
            with patch("experiments.verification_cell_verify1.public_semantic_boundary.subprocess.run", side_effect=OSError("injected prelaunch failure")):
                result = run(protocol, output)
            self.assertEqual(result["status"], "BOUNDARY_FAILURE")
            self.assertIsNone(result["actual_child_processes"])
            self.assertIsNone(result["actual_solve_invocations"])
            self.assertEqual(len(list(output.glob("*-ATTEMPT.json"))), 12)
            self.assertEqual(len(list(output.glob("*-RESULT.json"))), 12)


if __name__ == "__main__":
    unittest.main()
