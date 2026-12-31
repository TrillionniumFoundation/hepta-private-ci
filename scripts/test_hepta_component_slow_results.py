"""Offline controls over the retained run 52898434824 raw logs.

Only the positive inputs are original executions. Mutated copies below are
parser negatives; they are never new Rust execution receipts or permission.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import unittest

import hepta_cell_components_ubuntu_qualification as q


RETAINED = (
    Path(__file__).resolve().parents[1]
    / "research/decentralized_cell_continual_20261229_b949/integration_20261230"
    / "component_qualification_42ca_r2/actual_run_52898434824/raw"
)
PINS = {
    "01-observed-turn-client": (114046, "c0f9c38f4c897cfcbc6187cc695d362f496ab5ff9a87f07817743ad177d32763"),
    "03-adoption-next-request": (58891, "08084a1585372208133e7c2a6bbe650ab49b2a7dbc8ba65839e14937d2c47ffc"),
}


class RetainedSlowResultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ.get("HEPTA_COMPONENT_ORIGINAL_LOG_DIR", RETAINED))
        cls.before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in cls.root.iterdir() if p.is_file()}
        cls.records, cls.logs = {}, {}
        for stage, (size, digest) in PINS.items():
            record = json.loads((cls.root / (stage + ".json")).read_text())
            raw = (cls.root / record["log_file"]).read_bytes()
            if (len(raw), hashlib.sha256(raw).hexdigest()) != (size, digest):
                raise ValueError("not the original frozen Actions raw log")
            if (record["source_sha"] != "3a173352f87f8c5bde268c4adddf4d8c456e1ac0"
                    or record["run_id"] != "52898434824"
                    or record["command_exit_code"] != 0 or record["status"] != "passed"):
                raise ValueError("not the original completed component invocation")
            cls.records[stage], cls.logs[stage] = record, raw.decode("utf-8")

    @classmethod
    def tearDownClass(cls):
        after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in cls.root.iterdir() if p.is_file()}
        if after != cls.before:
            raise AssertionError("the original evidence was changed")

    def parse_copy(self, text):
        record = copy.deepcopy(self.records["03-adoption-next-request"])
        raw = text.encode("utf-8")
        record["log_bytes"] = len(raw)
        record["log_sha256"] = hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / record["log_file"]).write_bytes(raw)
            return q.named_cases(root, record, "codex-hepta-agentd::native_q24_encoder", q.ADOPTION_TESTS)

    def test_exact_original_logs_are_accepted_without_rewriting_original_failure(self):
        for stage, binary, expected, slow in [
            ("01-observed-turn-client", "codex-app-server-client", q.CLIENT_TESTS, 0),
            ("03-adoption-next-request", "codex-hepta-agentd::native_q24_encoder", q.ADOPTION_TESTS, 3),
        ]:
            with self.subTest(stage=stage):
                result = q.named_cases(self.root, self.records[stage], binary, expected)
                self.assertTrue(result["passed"], result)
                self.assertEqual(set(result["observed"]), set(expected))
                self.assertEqual(result["slow_count"], slow)
                self.assertEqual(result["slow_progress_events"], slow)
        original = json.loads((self.root / "03-adoption-next-request.cases.json").read_text())
        self.assertEqual(original, {"passed": False,
            "reason": "component summary contains failures, retries or different counts"})
        self.assertEqual(json.loads((self.root / "SUMMARY.json").read_text())["status"], "failed_or_incomplete")
        self.assertEqual(json.loads((self.root / "POSTPROCESS_NOT_STARTED.json").read_text())["status"], "not_started")
        self.assertEqual((self.root / "POSTPROCESS.patch").read_bytes(), b"")

    def test_retry_failure_missing_duplicate_and_unrelated_results_are_rejected(self):
        text = self.logs["03-adoption-next-request"]
        lines = text.splitlines(keepends=True)
        passed = next(line for line in lines if re.match(r"\s*PASS ", line))
        run = next(line for line in lines if re.match(r"\s*Nextest run ID ", line))
        variants = {
            "retry_slow": text.replace("TRY 1 SLOW", "TRY 2 SLOW", 1),
            "first_attempt_failure": text.replace("TRY 1 SLOW", "TRY 1 FAIL", 1),
            "flaky": text.replace(passed, passed.replace("PASS", "FLAKY", 1), 1),
            "duplicate_pass": text.replace(passed, passed + passed, 1),
            "missing_pass": text.replace(passed, "", 1),
            "other_pass_name": text.replace(passed, passed.replace(q.ADOPTION_TESTS[2], "other::test"), 1),
            "other_pass_binary": text.replace(passed, passed.replace("codex-hepta-agentd::native_q24_encoder", "other-binary"), 1),
            "second_run": text.replace(run, run + run, 1),
            "failed_summary": text.replace("3 passed (3 slow), 15 skipped", "2 passed (2 slow), 1 failed, 15 skipped", 1),
        }
        for name, changed in variants.items():
            with self.subTest(name=name):
                self.assertNotEqual(changed, text)
                self.assertFalse(self.parse_copy(changed)["passed"])

    def test_slow_count_identity_and_order_must_match_the_same_case(self):
        text = self.logs["03-adoption-next-request"]
        lines = text.splitlines(keepends=True)
        slow = next(line for line in lines if re.match(r"\s*TRY 1 SLOW ", line))
        passed = next(line for line in lines if re.match(r"\s*PASS ", line))
        variants = {
            "too_many": text.replace("(3 slow)", "(4 slow)", 1),
            "too_few": text.replace("(3 slow)", "(2 slow)", 1),
            "annotation_missing": text.replace(" (3 slow)", "", 1),
            "progress_missing": "".join(line for line in lines if not re.match(r"\s*TRY 1 SLOW ", line)),
            "duplicate_threshold": text.replace(slow, slow + slow, 1),
            "zero_threshold": text.replace(slow, slow.replace("30.000s", "0.000s"), 1),
            "above_completed_duration": text.replace(slow, slow.replace("30.000s", "32.000s"), 1),
            "after_pass": text.replace(slow, "", 1).replace(passed, passed + slow, 1),
            "unrelated_progress": text.replace(slow, slow.replace(q.ADOPTION_TESTS[2], "other::test"), 1),
            "other_progress_binary": text.replace(slow, slow.replace("codex-hepta-agentd::native_q24_encoder", "other-binary"), 1),
            "unrecognized_progress": text.replace(slow, slow.replace("TRY 1 SLOW", "SLOW"), 1),
        }
        for name, changed in variants.items():
            with self.subTest(name=name):
                self.assertNotEqual(changed, text)
                self.assertFalse(self.parse_copy(changed)["passed"])

    def test_exact_original_log_bytes_and_invocation_path_stay_bound(self):
        record = self.records["03-adoption-next-request"]
        for change in [
            {"log_bytes": record["log_bytes"] + 1},
            {"log_sha256": "0" * 64},
            {"log_file": "../" + record["log_file"]},
            {"log_file": "other.json." + "0" * 32 + ".log"},
        ]:
            with self.subTest(change=change):
                changed = dict(record, **change)
                self.assertFalse(q.named_cases(self.root, changed,
                    "codex-hepta-agentd::native_q24_encoder", q.ADOPTION_TESTS)["passed"])


if __name__ == "__main__":
    unittest.main()
