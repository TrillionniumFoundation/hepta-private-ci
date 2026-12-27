"""Tiny ordinary-directory fixtures only; simulated producer receipts are labelled.

No norm159 source, fixture generator, HIA or oracle is imported or executed.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("final_artifact_gate", HERE / "FINAL_ARTIFACT_GATE.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class GateFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="norm159-metadata-only-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.output = self.source / "compile_q1"
        self.output.mkdir()
        self.control = self.root / "control"
        self.control.mkdir()

    def put(self, path, value):
        raw = value if type(value) is bytes else gate.canonical(value) + b"\n"
        path.write_bytes(raw)
        return {"path": str(path), **gate.pin(raw)}

    def request(self):
        key = "wsp25-3b67-native-norm159-compile-v1-q1"
        runner_pin = self.put(self.source / "COMPILE.py", b"metadata fixture; never executed\n")
        files = {"COMPILE.py": {k: runner_pin[k] for k in ("bytes", "sha256")}}
        for i in range(42):
            row = self.put(self.source / ("fixture_%02d.txt" % i), b"fixture\n")
            files[Path(row["path"]).name] = {k: row[k] for k in ("bytes", "sha256")}
        manifest = self.put(self.source / "SOURCE_BUNDLE_MANIFEST.json", {
            "schema": "hepta.norm159.source-bundle-manifest.v1", "files": files})
        protocol = self.put(self.source / "COMPILE_PROTOCOL.json", {
            "operation_key": key, "new_sources": {"COMPILE.py": files["COMPILE.py"]}})
        protocol_pin = {k: protocol[k] for k in ("bytes", "sha256")}
        approval = self.put(self.source / "ROOT_COMPILE_APPROVAL.json", {
            "approved": True, "operation_key": key, "protocol": protocol_pin,
            "runner": files["COMPILE.py"], "fixture_only": True})
        start = self.put(self.control / "START.json", {
            "host": "rog", "idempotency_key": key, "cwd": str(self.source),
            "executable": "/usr/bin/python3", "args": ["-I", "-S", "-B",
            str(self.source / "COMPILE.py"), "--protocol", protocol["path"],
            "--protocol-sha256", protocol["sha256"], "--approval", approval["path"],
            "--approval-sha256", approval["sha256"], "--approval-bytes", str(approval["bytes"])]})
        producer = {"job_id": "fixture-not-an-H-job", "launch_nonce": "fixture-not-a-launch"}
        terminal = self.put(self.control / "TERMINAL.json", {
            **producer, "state": "succeeded", "exit_code": 0,
            "output_complete": True, "output_durable": True,
            "terminal_publication_confirmed": True, "cancelled": False,
            "timed_out": False, "fixture_only": True})
        result = self.put(self.output / "RESULT.json", {
            "schema": "hepta.norm159.compile-only-result.v1", "passed": True,
            "phase": "completed", "protocol": protocol_pin, "operation_key": key,
            "all_source_bytes_unchanged": True, "fixture_only": True})
        self.put(self.output / "payload.bin", b"small completed payload\n")
        return {"schema": gate.SCHEMA, "reviewed_authorized": True,
            "gate_source": {"path": str(HERE / "FINAL_ARTIFACT_GATE.py"),
                            **gate.pin((HERE / "FINAL_ARTIFACT_GATE.py").read_bytes())},
            "stage": "compile", "source_root": str(self.source),
            "output_root": str(self.output), "receipt_path": str(self.control / "GATE.json"),
            "producer_start_request": start, "producer_terminal": terminal,
            "producer_identity": producer, "source_manifest": manifest,
            "protocol": protocol, "result": result, "fixture_only": True}

    def test_complete_request_and_two_scans(self):
        request = self.request()
        result = gate.assess(request, HERE / "FINAL_ARTIFACT_GATE.py")
        self.assertTrue(result["passed"])
        expected = sum(p.stat().st_size for p in self.output.iterdir())
        self.assertEqual(result["complete_output"]["total_regular_file_bytes"], expected)
        self.assertIn("RESULT.json", result["complete_output"]["records"])
        self.assertFalse(Path(request["receipt_path"]).exists())

    def test_exact_small_boundary(self):
        self.put(self.output / "payload.bin", b"abc")
        self.put(self.output / "RESULT.json", b"1234")
        self.assertEqual(gate.snapshot(self.output, limit=7)["total_regular_file_bytes"], 7)

    def test_result_is_included_in_boundary(self):
        self.put(self.output / "payload.bin", b"abc")
        self.put(self.output / "RESULT.json", b"1234")
        with self.assertRaisesRegex(ValueError, "including RESULT"):
            gate.snapshot(self.output, limit=6)
        self.assertEqual((self.output / "RESULT.json").read_bytes(), b"1234")

    def test_changes_between_scans(self):
        target = self.output / "payload.bin"
        self.put(target, b"abc")
        first = gate.snapshot(self.output)
        for data in (b"xyz", b"longer"):
            target.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "between scans"):
                gate.same_snapshots(first, gate.snapshot(self.output))
        self.put(self.output / "added.bin", b"new")
        with self.assertRaisesRegex(ValueError, "between scans"):
            gate.same_snapshots(first, gate.snapshot(self.output))

    def test_symlink_special_and_hardlink_refusal(self):
        original = self.control / "external.bin"
        original.write_bytes(b"keep unchanged")
        target = self.output / "bad"
        for make in (lambda: target.symlink_to(original), lambda: os.mkfifo(target),
                     lambda: os.link(original, target)):
            make()
            with self.assertRaisesRegex(ValueError, "special output refused"):
                gate.snapshot(self.output)
            target.unlink()
        self.assertEqual(original.read_bytes(), b"keep unchanged")

    def test_trusted_terminal_completion_fields(self):
        request = self.request()
        original = json.loads(Path(request["producer_terminal"]["path"]).read_bytes())
        changes = {"state": "running", "output_complete": False, "output_durable": False,
                   "terminal_publication_confirmed": False, "cancelled": True,
                   "timed_out": True, "launch_nonce": "other", "exit_code": 1}
        for key, value in changes.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                gate.terminal_gate({**original, key: value}, request["producer_identity"])

    def test_failed_result_preserved(self):
        request = self.request()
        result_path = Path(request["result"]["path"])
        result = json.loads(result_path.read_bytes())
        result["passed"] = False
        request["result"] = self.put(result_path, result)
        with self.assertRaisesRegex(ValueError, "completed result"):
            gate.assess(request, HERE / "FINAL_ARTIFACT_GATE.py")
        self.assertFalse(json.loads(result_path.read_bytes())["passed"])

    def test_qualification_result_after_gates(self):
        value = {"schema": "hepta.native-norm159-qualification-result.v1", "passed": True,
                 "phase": "complete", "protocol": {"bytes": 1, "sha256": "x"},
                 "original_evidence_after": "all pinned files unchanged",
                 "pinned_inputs_after": "all reached source, evidence, dependency and control pins unchanged"}
        gate.result_gate(value, "qualification", value["protocol"], "key")
        for key in ("original_evidence_after", "pinned_inputs_after"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                gate.result_gate({**value, key: None}, "qualification", value["protocol"], "key")

    def test_wrong_source_or_result_pin(self):
        request = self.request()
        for key in ("gate_source", "result"):
            altered = {**request, key: {**request[key], "sha256": "0" * 64}}
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "identity differs"):
                gate.assess(altered, HERE / "FINAL_ARTIFACT_GATE.py")

    def test_receipt_cannot_change_measured_directory(self):
        request = self.request()
        request["receipt_path"] = str(self.output / "GATE.json")
        with self.assertRaisesRegex(ValueError, "outside measured"):
            gate.assess(request, HERE / "FINAL_ARTIFACT_GATE.py")
        self.assertFalse((self.output / "GATE.json").exists())

    def test_producer_original_key_is_bound(self):
        request = self.request()
        path = Path(request["producer_start_request"]["path"])
        start = json.loads(path.read_bytes())
        start["idempotency_key"] = "new-key-not-original"
        request["producer_start_request"] = self.put(path, start)
        with self.assertRaisesRegex(ValueError, "original producer request"):
            gate.assess(request, HERE / "FINAL_ARTIFACT_GATE.py")


if __name__ == "__main__":
    unittest.main(verbosity=2)
