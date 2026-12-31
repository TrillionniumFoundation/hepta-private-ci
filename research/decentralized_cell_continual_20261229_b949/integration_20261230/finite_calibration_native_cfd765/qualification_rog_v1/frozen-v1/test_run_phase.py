"""Preparation controls only; no Rust, native model or old-count execution."""
import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import RUN_PHASE as stage
from named_cases import named_cases

HERE = Path(__file__).parent
MANIFEST = json.loads((HERE / "SOURCE_MANIFEST.json").read_text())


def retained_log(directory, text):
    raw = text.encode()
    name = "01-test.json." + "a" * 32 + ".log"
    (directory / name).write_bytes(raw)
    return {"log_file": name, "log_bytes": len(raw), "log_sha256": hashlib.sha256(raw).hexdigest()}


def sample_output(indexed=False, slow=False):
    names = MANIFEST["expected_test_names"]
    lines = ["Nextest run ID 00000000-0000-0000-0000-000000000001 with nextest profile: local",
             "Starting 6 tests across 1 binary (130 tests skipped)"]
    for index, name in enumerate(names, 1):
        if slow and index == 1:
            lines.append(f"TRY 1 SLOW [> 0.005s] {stage.BINARY} {name}")
        ordinal = f"({index:3}/6) " if indexed else ""
        lines.append(f"PASS [0.010s] {ordinal}{stage.BINARY} {name}")
    note = " (1 slow)" if slow else ""
    lines.append(f"Summary [0.100s] 6 tests run: 6 passed{note}, 130 skipped")
    return "\n".join(lines) + "\n"


class PreparationControls(unittest.TestCase):
    def test_only_fixed_six_test_filter_and_ordered_postprocessing_commands(self):
        self.assertEqual(stage.command("test"),
                         [stage.JUST, "test", "--locked", "-p", stage.BINARY, "--lib",
                          "research_count_confidence::tests::", "--test-threads=1"])
        self.assertEqual(stage.command("fix"), [stage.JUST, "fix", "--locked", "-p", stage.BINARY])
        self.assertEqual(stage.command("fmt"), [stage.JUST, "fmt", "--base", stage.PARENT])
        with self.assertRaises(ValueError):
            stage.command("all")
        self.assertEqual(MANIFEST["calls"], {"confidence": 14, "failure_budget": 8, "total": 22})

    def test_unbound_environment_cannot_reach_any_tool_identity_or_native_command(self):
        with patch.object(stage, "ident", side_effect=AssertionError("must not read tools")):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                stage.tool_state({"schema": "hepta.finite-calibration.rog-environment.v1",
                                  "source_commit": stage.SOURCE, "host": "rog", "tools": []})

    def test_exact_owned_resource_gate_has_legal_and_wrong_resource_controls(self):
        legal = {"memory.max": "2147483648", "cpu.max": "100000 100000", "own_pid_member": True}
        with patch.object(stage.os, "sched_getaffinity", return_value={3}), \
             patch.object(stage.resource, "getrlimit", return_value=(17179869184, 17179869184)):
            stage.require_limits(legal)
            for key, value in (("memory.max", "max"), ("memory.max", "4294967296"),
                               ("cpu.max", "max 100000"), ("own_pid_member", False)):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    stage.require_limits({**legal, key: value})
        with patch.object(stage.os, "sched_getaffinity", return_value={0, 1}), \
             patch.object(stage.resource, "getrlimit", return_value=(17179869184, 17179869184)):
            with self.assertRaises(ValueError):
                stage.require_limits(legal)

    def test_bounded_descriptor_read_rejects_symlink_and_oversize(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "input"
            p.write_bytes(b"abcd")
            self.assertEqual(stage.load_regular(p, 4), b"abcd")
            with self.assertRaises(ValueError):
                stage.load_regular(p, 3)
            link = root / "link"
            link.symlink_to(p)
            with self.assertRaises(OSError):
                stage.load_regular(link, 4)

    def test_streaming_identity_agrees_with_independent_original_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "file"
            data = b"abc\0def\n" * 200000
            p.write_bytes(data)
            got = stage.ident(p)
            self.assertEqual(got["bytes"], len(data))
            self.assertEqual(got["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(got["git_blob"], hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest())

    def test_original_retained_rog_130_log_is_parsed_without_rerunning_old_tests(self):
        raw = (HERE / "fixtures" / "original_bellman_130.stderr.log").read_bytes()
        pin = json.loads((HERE / "fixtures" / "ORIGINAL_LOG_PIN.json").read_text())
        self.assertEqual(len(raw), pin["bytes"])
        self.assertEqual(hashlib.sha256(raw).hexdigest(), pin["sha256"])
        names = re.findall(r"^\s*PASS \[[^\]]+\] \(\s*\d+/130\) codex-hepta-bellman-operator (\S+)$",
                           raw.decode(), re.M)
        self.assertEqual(len(names), 130)
        self.assertEqual(len(set(names)), 130)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = retained_log(root, raw.decode())
            result = named_cases(root, receipt, stage.BINARY, names)
            self.assertTrue(result["passed"], result)
            self.assertFalse(named_cases(root, receipt, stage.BINARY, MANIFEST["expected_test_names"])["passed"])

    def test_both_observed_output_styles_preserve_original_slow_semantics(self):
        for indexed in (False, True):
            for slow in (False, True):
                with self.subTest(indexed=indexed, slow=slow), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    receipt = retained_log(root, sample_output(indexed, slow))
                    result = named_cases(root, receipt, stage.BINARY, MANIFEST["expected_test_names"])
                    self.assertTrue(result["passed"], result)
                    self.assertEqual(result["slow_count"], int(slow))

    def test_indexed_missing_repeated_mixed_and_wrong_total_records_are_refused(self):
        original = sample_output(indexed=True)
        variants = [
            original.replace("(  2/6)", "(  1/6)"),
            original.replace("(  2/6)", "(  2/7)"),
            original.replace("(  2/6) ", ""),
            original.replace("(  2/6)", "(  3/6)"),
            original.replace(MANIFEST["expected_test_names"][1], "unrelated::test"),
            original + "Nextest run ID 00000000-0000-0000-0000-000000000002 with nextest profile: local\n",
            original.replace("6 passed", "6 passed (1 slow)"),
        ]
        for text in variants:
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.assertFalse(named_cases(root, retained_log(root, text), stage.BINARY,
                                             MANIFEST["expected_test_names"])["passed"])

    def test_receipt_mismatch_failures_and_retries_remain_rejected(self):
        for text in (
            sample_output().replace("6 passed", "5 passed, 1 failed"),
            sample_output().replace("PASS [0.010s]", "TRY 2 PASS [0.010s]", 1),
            sample_output() + "FAIL [0.001s] wrong::case\n",
        ):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.assertFalse(named_cases(root, retained_log(root, text), stage.BINARY,
                                             MANIFEST["expected_test_names"])["passed"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = retained_log(root, sample_output())
            (root / receipt["log_file"]).write_text(sample_output().replace("6 passed", "0 passed"))
            self.assertFalse(named_cases(root, receipt, stage.BINARY, MANIFEST["expected_test_names"])["passed"])

    def test_postprocess_requires_retained_success_and_unchanged_original_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "test").mkdir()
            directory = root / "test"
            current = {"head": stage.SOURCE, "tree": stage.TREE, "files": {}, "changed_paths": []}
            log = retained_log(directory, sample_output())
            (directory / "out.log").write_bytes(b"")
            result = named_cases(directory, log, stage.BINARY, MANIFEST["expected_test_names"])
            receipt = {"schema": "hepta.finite-calibration.rog-phase-receipt.v1",
                       "source_commit": stage.SOURCE, "phase": "test", "passed": True,
                       "after": current, "argv": stage.command("test"),
                       "supervision": {"complete_tree_quiescent": True},
                       "stdout": {"name": "out.log", **stage.ident(directory / "out.log")},
                       "stderr": {"name": log["log_file"], **stage.ident(directory / log["log_file"])},
                       "test_log": log, "named_cases": result}
            stage.write_new(directory / "RECEIPT.json", receipt)
            with patch.object(stage, "ROOT", root):
                self.assertEqual(stage.prior_phase("fix", MANIFEST, current)["phase"], "test")
                with self.assertRaises(ValueError):
                    stage.prior_phase("fix", MANIFEST, {**current, "head": "0" * 40})
                (directory / log["log_file"]).write_text("replaced")
                with self.assertRaises(ValueError):
                    stage.prior_phase("fix", MANIFEST, current)


if __name__ == "__main__":
    unittest.main()
