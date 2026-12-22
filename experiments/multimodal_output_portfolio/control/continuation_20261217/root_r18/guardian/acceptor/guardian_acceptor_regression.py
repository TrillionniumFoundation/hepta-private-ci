"""Offline regression against the six exact acceptance statements from the pinned repaired source.
No source module is imported or run; no test binary, subprocess, network, H or prior-output write.
Usage: python3 -I -B guardian_acceptor_regression.py /path/to/repaired_source.py
"""
import ast
import copy
import hashlib
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import unittest

SOURCE_SHA256 = "53e9c1da2c3ad92843b1852fc45b3b8a95f3654e7d71d1e3076743650feac47d"
SOURCE_BYTES = 11606
RAW_STDOUT_SHA256 = "4f21c4d5f7c99e1ac3f37d12edf2ac2e53a808dd08cb42c70d1f83ba7346b3bf"
RAW_STDOUT = "\nrunning 1 test\ntest suite::network_approval::guardian_receives_exact_trigger_for_single_network_request ... ok\n\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1425 filtered out; finished in 0.43s\n\n"
CASE = "suite::network_approval::guardian_receives_exact_trigger_for_single_network_request"

class Rejected(RuntimeError):
    pass

def need(ok, reason):
    if not ok:
        raise Rejected(reason)

def load_actual_acceptor(source_path):
    raw = Path(source_path).read_bytes()
    if len(raw) != SOURCE_BYTES or hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise RuntimeError("repaired source identity mismatch")
    if len(RAW_STDOUT.encode()) != 211 or hashlib.sha256(RAW_STDOUT.encode()).hexdigest() != RAW_STDOUT_SHA256:
        raise RuntimeError("exact saved stdout fixture mismatch")
    module = ast.parse(raw, filename=str(source_path))
    main = next(n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    guarded = [n for n in main.body if isinstance(n, ast.Try)]
    if len(guarded) != 1:
        raise RuntimeError("one actual guarded main block expected")
    statements = guarded[0].body
    positions = [i for i, n in enumerate(statements) if isinstance(n, ast.Assign)
                 and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                 and n.targets[0].id == "skips"]
    if len(positions) != 1:
        raise RuntimeError("one actual acceptance block expected")
    block = statements[positions[0]:positions[0] + 6]
    for node, name in zip(block[:4], ("skips", "body_rows", "runs", "results")):
        if not isinstance(node, ast.Assign) or not isinstance(node.targets[0], ast.Name) or node.targets[0].id != name:
            raise RuntimeError("exact acceptance assignments changed")
    if len(block) != 6 or not isinstance(block[4], ast.Assign) or not isinstance(block[4].targets[0], ast.Subscript):
        raise RuntimeError("actual acceptance record assignment expected")
    target = block[4].targets[0]
    if not isinstance(target.value, ast.Name) or target.value.id != "outcome" or not isinstance(target.slice, ast.Constant) or target.slice.value != "acceptance":
        raise RuntimeError("exact acceptance result field expected")
    call = block[5]
    if not isinstance(call, ast.Expr) or not isinstance(call.value, ast.Call) or not isinstance(call.value.func, ast.Name) or call.value.func.id != "need":
        raise RuntimeError("actual final need gate expected")
    wrapper = ast.parse("def evaluate(text, exit_code=0, pins_unchanged=True):\n    child = SimpleNamespace(returncode=exit_code)\n    outcome = {'pins_unchanged': pins_unchanged}\n    return outcome['acceptance']\n")
    wrapper.body[0].body[2:2] = copy.deepcopy(block)
    ast.fix_missing_locations(wrapper)
    scope = dict(re=re, CASE=CASE, need=need, SimpleNamespace=SimpleNamespace)
    exec(compile(ast.unparse(wrapper), "<exact-pure-acceptance-statements>", "exec"), scope)
    return scope["evaluate"]

class AcceptanceRegression(unittest.TestCase):
    evaluate = None

    def test_real_saved_success_is_accepted(self):
        accepted = self.evaluate(RAW_STDOUT + "\n")
        self.assertEqual(accepted["body_rows"], [(CASE, "ok")])
        self.assertEqual(accepted["run_counts"], ["1"])
        self.assertEqual(accepted["libtest_results"], [("ok", "1", "0", "0", "0", "1425")])
        self.assertEqual(accepted["skip_markers"], [])

    def test_original_counterexample_is_reproduced(self):
        legacy = re.compile(r"skipping test|skipped test|test .*ignored", re.I)
        hits = [line for line in RAW_STDOUT.splitlines() if legacy.search(line)]
        self.assertEqual(hits, ["test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1425 filtered out; finished in 0.43s"])

    def test_real_remote_skip_is_rejected(self):
        with self.assertRaises(Rejected):
            self.evaluate(RAW_STDOUT + "Skipping test because it requires a remote test environment.\n")

    def test_real_sandbox_skip_is_rejected(self):
        with self.assertRaises(Rejected):
            self.evaluate(RAW_STDOUT + "CODEX_SANDBOX is set to 'seatbelt', skipping test.\n")

    def test_ignored_case_rows_with_and_without_reason_are_rejected(self):
        for suffix in ("ignored", "ignored, needs an external service"):
            with self.subTest(suffix=suffix), self.assertRaises(Rejected):
                self.evaluate(RAW_STDOUT + "test " + CASE + " ... " + suffix + "\n")

    def test_positive_ignored_summary_is_still_rejected(self):
        with self.assertRaises(Rejected):
            self.evaluate(RAW_STDOUT.replace("0 ignored", "1 ignored"))

    def test_wrong_case_and_zero_run_are_rejected(self):
        for text in (RAW_STDOUT.replace(CASE, "suite::wrong_case"),
                     RAW_STDOUT.replace("running 1 test", "running 0 tests")):
            with self.subTest(text=text), self.assertRaises(Rejected):
                self.evaluate(text)

    def test_nonzero_exit_and_changed_pins_are_rejected(self):
        for kwargs in (dict(exit_code=1), dict(pins_unchanged=False)):
            with self.subTest(kwargs=kwargs), self.assertRaises(Rejected):
                self.evaluate(RAW_STDOUT, **kwargs)

    def test_duplicate_case_or_summary_is_rejected(self):
        summary = next(line for line in RAW_STDOUT.splitlines() if line.startswith("test result:"))
        for extra in ("test " + CASE + " ... ok\n", summary + "\n"):
            with self.subTest(extra=extra), self.assertRaises(Rejected):
                self.evaluate(RAW_STDOUT + extra)

    def test_word_ignored_without_a_status_row_is_not_a_skip(self):
        accepted = self.evaluate(RAW_STDOUT + "test diagnostics: ignored is quoted text, not a status row.\n")
        self.assertEqual(accepted["skip_markers"], [])

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: guardian_acceptor_regression.py /path/to/repaired_source.py")
    source_path = sys.argv.pop(1)
    AcceptanceRegression.evaluate = staticmethod(load_actual_acceptor(source_path))
    unittest.main()
