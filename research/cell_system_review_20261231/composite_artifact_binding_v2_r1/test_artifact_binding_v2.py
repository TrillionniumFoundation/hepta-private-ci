"""Bounded synthetic artifact-integrity tests; never scientific qualification."""
import copy
import gzip
from pathlib import Path
import tempfile
import time
import unittest
import artifact_binding_v2 as binding


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def fingerprint(root):
    return {str(p.relative_to(root)): binding.digest(p.read_bytes())
            for p in root.rglob("*") if p.is_file() and not p.is_symlink()}


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="artifact-v2-fixture-")
        self.addCleanup(self.temp.cleanup)
        self.run = Path(self.temp.name) / "run"
        self.run.mkdir()
        self.deadline = time.perf_counter() + 10
        self.stages = [{"stage": name, "returncode": 0, "elapsed_seconds": 0.0,
                        "remaining_budget_before_seconds": 1.0, "command": ["NO_MODEL_FIXTURE", name]}
                       for name in binding.STAGES]
        for name in binding.ROOT_FILES:
            raw = (gzip.compress(b'{"test_only":true}\n', mtime=0)
                   if name.endswith(".gz") else binding.canonical({"test_only": True, "name": name}))
            write(self.run / name, raw)
        self.protocol = {
            "final_eligibility": {"final_schema": binding.FINAL_SCHEMA,
                                  "artifact_set_schema": binding.SET_SCHEMA},
            "sources": {name: binding.digest(Path(binding.__file__).read_bytes()) for name in
                        ("artifact_binding_v2.py", "quality_execution_v2.py", "run_quality_v2.py")},
            "safe_composite_artifact_sha256": binding.digest((self.run / "SAFE_COMPOSITE_ARTIFACT.json").read_bytes()),
            "test_only": True,
        }
        write(self.run / "PROTOCOL.json", binding.canonical(self.protocol))
        for stage, entry in zip(binding.STAGES, self.stages):
            for suffix in ("json", "stdout", "stderr"):
                raw = (binding.canonical(entry) if suffix == "json"
                       else b"NO_MODEL_FIXTURE\n" if suffix == "stdout" else b"")
                write(self.run / ("process_logs/" + stage + "." + suffix), raw)
        self.raws = binding.capture_artifacts(self.run, final_present=False, deadline=self.deadline)
        members = binding.artifact_set(self.raws)
        self.final = {
            "schema": binding.FINAL_SCHEMA, "status": "NoUpdate",
            "execution_succeeded": True, "scientific_status": "NoUpdate",
            "eligibility_authority": "FINAL_EXECUTION_DECISION.json only",
            "execution_checks": {}, "completion_checks": {}, "error": None,
            "stages": self.stages, "protocol_sha256": binding.digest(self.raws["PROTOCOL.json"]),
            "scientific_decision_sha256": binding.digest(self.raws["ADOPTION_RESULT.json"]),
            "elapsed_seconds": 0.0, "finished_utc": "SYNTHETIC_MECHANICAL_FIXTURE",
            "production_model_modified": False, "old_single_context_decision": "NoUpdate",
            "artifact_set": members, "artifact_set_sha256": binding.artifact_set_digest(members),
        }
        self.expected = self.publish(self.final)

    def publish(self, value):
        raw = binding.canonical(value)
        write(self.run / binding.FINAL_NAME, raw)
        return binding.digest(raw)

    def read(self, expected=None, deadline=None):
        return binding.read_bound_run(self.run, expected or self.expected,
                                      deadline=self.deadline if deadline is None else deadline)

    def replace_manifest(self, value):
        value["artifact_set_sha256"] = binding.artifact_set_digest(value["artifact_set"])
        return self.publish(value)

    def test_01_complete_same_bytes_read_only(self):
        before = fingerprint(self.run)
        raw, final, files = self.read()
        self.assertEqual(files, self.raws)
        self.assertEqual(len(files), 18)
        self.assertEqual(len(before), 19)
        self.assertEqual(final["status"], "NoUpdate")
        self.assertEqual(binding.digest(raw), self.expected)
        self.assertEqual(fingerprint(self.run), before)

    def test_02_each_original_member_tamper_is_rejected(self):
        final_raw = (self.run / binding.FINAL_NAME).read_bytes()
        for name in binding.ARTIFACT_NAMES:
            with self.subTest(path=name):
                path = self.run / name
                old = path.read_bytes()
                path.write_bytes(old + b"changed")
                before = fingerprint(self.run)
                with self.assertRaises((ValueError, OSError)):
                    self.read()
                self.assertEqual(fingerprint(self.run), before)
                self.assertEqual((self.run / binding.FINAL_NAME).read_bytes(), final_raw)
                path.write_bytes(old)

    def test_03_extra_member_rejected(self):
        write(self.run / "unbound-extra.json", b"{}")
        with self.assertRaisesRegex(ValueError, "exact successful"):
            self.read()

    def test_04_missing_empty_stderr_rejected(self):
        (self.run / "process_logs/predict.stderr").unlink()
        with self.assertRaisesRegex(ValueError, "exact three-stage"):
            self.read()

    def test_05_manifest_fields_order_types_and_totals_strict(self):
        for kind in ("missing", "duplicate", "order", "path", "unknown", "bool", "sum", "bound"):
            with self.subTest(kind=kind):
                value = copy.deepcopy(self.final)
                rows = value["artifact_set"]["files"]
                if kind == "missing": rows.pop()
                elif kind == "duplicate": rows[1] = dict(rows[0])
                elif kind == "order": rows.reverse()
                elif kind == "path": rows[0]["path"] = "../escape"
                elif kind == "unknown": rows[0]["unbound"] = True
                elif kind == "bool": rows[0]["bytes"] = True
                elif kind == "sum": value["artifact_set"]["total_bytes"] += 1
                else: value["artifact_set"]["total_bytes"] = binding.MAX_TOTAL_BYTES + 1
                expected = self.replace_manifest(value)
                with self.assertRaises(ValueError):
                    self.read(expected)

    def test_06_replaced_final_does_not_replace_original_pin(self):
        value = copy.deepcopy(self.final)
        value["elapsed_seconds"] = 99.0
        self.publish(value)
        with self.assertRaisesRegex(ValueError, "original pinned V2"):
            self.read()

    def test_07_v1_final_is_not_upgraded(self):
        value = copy.deepcopy(self.final)
        value["schema"] = "hepta.safe-gate.final-execution-decision.v1"
        del value["artifact_set"]
        del value["artifact_set_sha256"]
        expected = self.publish(value)
        with self.assertRaisesRegex(ValueError, "V1 cannot be upgraded"):
            self.read(expected)

    def test_08_unfrozen_v2_protocol_cannot_be_sealed(self):
        raw = dict(self.raws)
        protocol = copy.deepcopy(self.protocol)
        del protocol["final_eligibility"]["final_schema"]
        raw["PROTOCOL.json"] = binding.canonical(protocol)
        with self.assertRaisesRegex(ValueError, "not declared"):
            binding.artifact_set(raw)

    def test_09_safe_artifact_still_binds_original_protocol(self):
        write(self.run / "SAFE_COMPOSITE_ARTIFACT.json", b'{"changed":true}')
        raw = binding.capture_artifacts(self.run, final_present=True, deadline=self.deadline)
        value = copy.deepcopy(self.final)
        value["artifact_set"] = binding.artifact_set(raw)
        expected = self.replace_manifest(value)
        with self.assertRaisesRegex(ValueError, "safe-composite"):
            self.read(expected)

    def test_10_stage_receipt_must_match_final(self):
        write(self.run / "process_logs/score.json", binding.canonical({"changed": True}))
        raw = binding.capture_artifacts(self.run, final_present=True, deadline=self.deadline)
        value = copy.deepcopy(self.final)
        value["artifact_set"] = binding.artifact_set(raw)
        expected = self.replace_manifest(value)
        with self.assertRaisesRegex(ValueError, "stage receipt differ"):
            self.read(expected)

    def test_11_symlink_input_and_directory_rejected(self):
        path = self.run / "SCORES.json"
        raw = path.read_bytes()
        outside = Path(self.temp.name) / "outside.json"
        outside.write_bytes(raw)
        path.unlink()
        path.symlink_to(outside)
        with self.assertRaises((ValueError, OSError)):
            self.read()
        path.unlink()
        path.write_bytes(raw)
        alias = Path(self.temp.name) / "run-alias"
        alias.symlink_to(self.run, target_is_directory=True)
        with self.assertRaises((ValueError, OSError)):
            binding.read_bound_run(alias, self.expected, deadline=self.deadline)

    def test_12_deadline_and_sparse_oversize_fail_before_consumption(self):
        with self.assertRaisesRegex(ValueError, "deadline expired"):
            self.read(deadline=0)
        path = self.run / "inputs.jsonl.gz"
        with path.open("wb") as handle:
            handle.truncate(binding.MAX_FILE_BYTES + 1)
        with self.assertRaisesRegex(ValueError, "bounded regular"):
            self.read()


if __name__ == "__main__":
    unittest.main(verbosity=2)
