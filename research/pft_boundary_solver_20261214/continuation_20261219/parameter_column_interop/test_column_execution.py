"""Only synthetic arrays/local children and fake CLI observations; no provider/model."""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import numpy as np
import build_column_task as builder
import column_admission as admission
from column_cloud import Cloud
import column_coordinate as coordinate
import column_inputs as inputs
import column_reference as reference
import column_wire as wire
import column_worker as worker
import qualified_v7_supervise as qualified
import supervise_columns as supervisor
import verified_column_entry as gate

HERE = Path(__file__).resolve().parent
FREEZE = wire.sha((HERE / "EXECUTION_SOURCE_FREEZE.json").read_bytes())


def field_spec(value):
    return {"shape": list(value.shape), "dtype": str(value.dtype), "bytes": value.nbytes,
            "raw_bytes_sha256": wire.sha(value.tobytes())}


def fixture(root):
    original = root / "synthetic_reference"
    original.mkdir()
    a = np.zeros((18, 128), dtype="<f8")
    for row in range(18):
        a[row, row if row < 9 else 64 + row - 9] = 1
    c = np.array([[0.25, -0.125], [0.5, 0.25]], dtype="<f8")
    parent = np.zeros((2, 128), dtype="<f4")
    old = parent.copy()
    old[:, :2] = c.T
    construction = wire.write_npz(original / "CONSTRUCTION.npz", H=a[:2], P=a[2:], C=c,
        forbidden_old_dual=np.full((18, 2), np.nan), forbidden_old_proposal=np.full((128, 2), np.nan))
    installation = wire.write_npz(original / "INSTALLATION.npz", parent_two_rows=parent, installed_two_rows=old)
    design = {"reference_run": str(original), "input_archives": {
        "construction": {**construction, "filename": "CONSTRUCTION.npz"},
        "installation": {**installation, "filename": "INSTALLATION.npz"}},
        "allowed_initial_array_fields": {name: field_spec(value) for name, value in (("H", a[:2]), ("P", a[2:]), ("C", c))},
        "allowed_initial_installation_field": {"parent_two_rows": field_spec(parent)},
        "delayed_comparison_field": {"installed_two_rows": field_spec(old)}}
    execution = {"run_id": "synthetic-only", "physical_origins": ["synthetic-local-0", "synthetic-local-1"],
        "cloud_job_keys": {"gram": "synthetic-gram", "update": "synthetic-update"},
        "registered_binding": {"profile_hash": "a" * 64, "endpoint": "synthetic-endpoint",
                               "kernel_id": "synthetic-kernel", "session_id": "synthetic-session"}}
    output = root / "output"
    output.mkdir()
    return design, execution, output, old


def local_child(runner, script, args):
    manifest = wire.read_json(HERE / "EXECUTION_SOURCE_FREEZE.json")
    argv = qualified.bootstrap_argv(str(Path(sys.executable).resolve()), HERE / "verified_column_entry.py",
        manifest["files"]["verified_column_entry.py"], ["--source-root", str(HERE),
        "--source-freeze-sha256", FREEZE, "--script", script, "--", *args])
    return runner.run("synthetic_worker", argv, {"synthetic_only": True}, 20, 1073741824, 20)[0]


class ExecutionTests(unittest.TestCase):
    def test_synthetic_two_stage_processes_and_late_seal(self):
        with tempfile.TemporaryDirectory(prefix="pft_columns_") as directory:
            root = Path(directory)
            design, execution, output, expected = fixture(root)
            prepared, prepared_spec = inputs.prepare(output, design, execution, FREEZE)
            self.assertEqual(prepared["materialized_historical_fields"], ["H", "P", "C", "parent_two_rows"])
            transport = root / "local_process_evidence"
            transport.mkdir()
            ledger = qualified.Ledger(transport, time.monotonic(), time.process_time())
            bounds = {"cleanup_reserve_seconds": 6, "local_command_file_bytes": 1048576,
                      "local_command_output_bytes": 1048576}
            runner = qualified.CommandRunner(transport, ledger, bounds, time.monotonic() + 90)

            def phase_response(phase, owner, request_spec):
                packet_spec = prepared["owners"][owner]["packet"]
                if owner == 0:
                    value = local_child(runner, "column_worker.py", ["--packet", packet_spec["path"],
                        "--request", request_spec["path"], "--request-sha256", request_spec["sha256"],
                        "--output", str(output / ("RESPONSE_" + phase + "_0.json"))])
                else:
                    raw = builder.build(HERE, {"freeze_sha256": FREEZE},
                        wire.pinned(Path(packet_spec["path"]), packet_spec),
                        wire.pinned(Path(request_spec["path"]), request_spec))
                    code = qualified.colab_resource_wrapper(raw)
                    path = output / ("SYNTHETIC_EMBEDDED_" + phase + ".py")
                    wire.write_new(path, code)
                    value = runner.run("synthetic_embedded", [str(Path(sys.executable).resolve()), "-I", "-B", str(path)],
                        {"synthetic_only": True, "not_colab": True}, 20, 1073741824, 120)[0]
                completed = {"schema": "pft.parameter-column.owner-completion.v1", "owner_id": owner, "phase": phase,
                    "physical_origin": execution["physical_origins"][owner], "packet": packet_spec,
                    "request": request_spec, "response": value["response"], "transport_verified": True,
                    "cloud_key": execution["cloud_job_keys"][phase], "binding": execution["registered_binding"],
                    "synthetic_transport_fixture": True}
                return wire.write_json(output / ("COMPLETION_" + phase + "_%d.json" % owner), completed)

            grams = [phase_response("gram", owner, prepared["owners"][owner]["gram_request"]) for owner in (0, 1)]
            solved, solved_spec = coordinate.solve(output, prepared, {"owners": grams}, execution, FREEZE)
            self.assertEqual(solved["numerical"]["linear_solves_completed"], 1)
            self.assertEqual(solved["numerical"]["condition"], 1.0)
            updates = [phase_response("update", owner, solved["update_requests"][owner]) for owner in (0, 1)]
            value, _ = coordinate.finalize(output, prepared,
                {"prepared": prepared_spec, "solved": solved_spec, "owners": updates}, design, execution, FREEZE)
            self.assertTrue(value["interop_passed"])
            self.assertEqual(value["comparison"]["compared_words"], 256)
            self.assertEqual(len(runner.receipts), 4)
            self.assertTrue(all(item["local_process_group_stopped"] for item in runner.receipts))
            saved = wire.read_npz(output / "LATE_REFERENCE_WORDS.npz", value["comparison"]["late_reference"],
                                   ["reference_words", "candidate_words"])
            np.testing.assert_array_equal(saved["candidate_words"], expected.view("<u4"))
            np.testing.assert_array_equal(saved["candidate_words"], saved["reference_words"])
            with self.assertRaises(FileExistsError):
                coordinate.solve(output, prepared, {"owners": grams}, execution, FREEZE)

    def test_late_reference_is_after_fsync_and_retains_both_word_arrays(self):
        with tempfile.TemporaryDirectory(prefix="pft_seal_") as directory:
            root = Path(directory)
            design, _, output, old = fixture(root)
            candidate = old.copy()
            candidate[1, 127] = -0.0
            arrays = {"installed_rows": candidate, "U": np.zeros((128, 2)),
                      "proposal_residual": np.zeros((18, 2)), "installed_residual": np.zeros((18, 2))}
            observed = []
            original_field = inputs.checked_field
            original_fsync = wire.fsync_directory

            def synced(path):
                original_fsync(path)
                observed.append("fsync")

            def checked(archive, name, spec, reads):
                self.assertEqual(name, "installed_two_rows")
                self.assertTrue((output / "CANDIDATE_SEALED.json").is_file())
                self.assertIn("fsync", observed)
                seal = wire.read_json(output / "CANDIDATE_SEALED.json")
                wire.pinned(Path(seal["candidate"]["path"]), seal["candidate"])
                observed.append("late_read")
                return original_field(archive, name, spec, reads)

            with mock.patch.object(wire, "fsync_directory", side_effect=synced), mock.patch.object(inputs, "checked_field", side_effect=checked):
                value = inputs.seal_and_compare(output, arrays, {"synthetic_only": True}, design, {})
            self.assertEqual(value["unequal_words"], 1)
            self.assertEqual(value["numerical_max_abs_difference"], 0.0)
            self.assertEqual(observed.count("late_read"), 1)
            saved = wire.read_npz(Path(value["late_reference"]["path"]), value["late_reference"],
                                 ["candidate_words", "reference_words"])
            self.assertEqual(int(saved["candidate_words"][1, 127]), 2147483648)
            self.assertEqual(int(saved["reference_words"][1, 127]), 0)

    def test_failed_seal_never_reads_late_array(self):
        with tempfile.TemporaryDirectory(prefix="pft_no_seal_") as directory:
            design, _, output, old = fixture(Path(directory))
            original = wire.write_json

            def fail_seal(path, value):
                if path.name == "CANDIDATE_SEALED.json":
                    raise OSError("synthetic fsync/seal failure")
                return original(path, value)

            with mock.patch.object(wire, "write_json", side_effect=fail_seal), mock.patch.object(inputs, "checked_field") as field:
                with self.assertRaises(OSError):
                    inputs.seal_and_compare(output, {"installed_rows": old}, {}, design, {})
                field.assert_not_called()
            self.assertTrue((output / "CANDIDATE.npz").exists())
            self.assertFalse((output / "LATE_REFERENCE_WORDS.npz").exists())

    def test_wrong_phase_and_source_are_rejected(self):
        packet = {"schema": "pft.parameter-column.packet.v1", "run_id": "synthetic", "owner_id": 0,
            "columns": [0, 64], "A": wire.encode(np.eye(18, 64)), "parent": wire.encode(np.zeros((2, 64), dtype="<f4"))}
        request = inputs.make_request(packet, {"sha256": wire.sha(wire.canonical(packet))}, "gram", FREEZE)
        context = {"freeze_sha256": FREEZE, "started": time.monotonic(), "cpu_started": time.process_time()}
        response = worker.execute(packet, request, context)
        wrong = copy.deepcopy(response)
        wrong["phase"] = "update"
        with self.assertRaisesRegex(ValueError, "phase_mismatch"):
            wire.response_identity(wrong, request, packet, FREEZE)
        wrong = copy.deepcopy(response)
        wrong["source_freeze_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "source_or_request"):
            wire.response_identity(wrong, request, packet, FREEZE)

    def test_source_tamper_stops_before_numerical_import(self):
        manifest, raw = gate.admit(HERE, FREEZE)
        with tempfile.TemporaryDirectory(prefix="pft_source_gate_") as directory:
            root = Path(directory)
            for name, content in raw.items():
                (root / name).write_bytes(content)
            (root / "EXECUTION_SOURCE_FREEZE.json").write_bytes((HERE / "EXECUTION_SOURCE_FREEZE.json").read_bytes())
            (root / "column_reference.py").write_bytes(raw["column_reference.py"] + b"\nraise RuntimeError('MUST_NOT_IMPORT')\n")
            probe = ("import importlib.util,sys; p=sys.argv[1];s=importlib.util.spec_from_file_location('g',p);"
                     "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);"
                     "\ntry:m.admit(sys.argv[2],sys.argv[3])\n"
                     "except ValueError as e:\n assert 'source_mismatch' in str(e)\n assert 'numpy' not in sys.modules\n print('source_gate_before_numpy')\n"
                     "else:raise AssertionError('tampered source admitted')\n")
            done = subprocess.run([sys.executable, "-I", "-B", "-c", probe,
                str(HERE / "verified_column_entry.py"), str(root), FREEZE], capture_output=True, timeout=10)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(done.stdout.strip(), b"source_gate_before_numpy")

    def test_unknown_submit_preserves_key_and_job_and_never_replays(self):
        with tempfile.TemporaryDirectory(prefix="pft_unknown_") as directory:
            root = Path(directory)
            protocol = wire.read_json(HERE / "EXECUTION_PROTOCOL.json")
            ledger = mock.Mock()
            observed = wire.write_json(root / "submit_stdout.json", {"job_id": "unvalidated-synthetic-job"})
            runner = mock.Mock(last_receipt={"stage": "gram_colab_submit", "stdout": observed})
            calls = []

            def local_call(stage, script, args):
                path = Path(args[args.index("--output") + 1])
                return {"base_code": wire.write_new(path, b"pass\n")}, {}

            cloud = Cloud(root, HERE, protocol, FREEZE, ledger, runner, local_call)

            def cli(stage, tail):
                calls.append(tail[0])
                if tail[0] == "inspect-key":
                    return {"idempotency_key": tail[-1], "found": False, "ledger_present": True,
                        "absence_verified": True, "job": None, **protocol["registered_binding"]}, {"call_id": "synthetic-inspection"}
                raise qualified.Stopped("synthetic_unknown_submit")

            cloud.cloud_call = cli
            cloud.inspect("gram")
            with self.assertRaisesRegex(qualified.Stopped, "unknown_submit"):
                cloud.run("gram", {"path": "/synthetic/packet"}, {"path": "/synthetic/request", "sha256": "a" * 64})
            self.assertEqual(cloud.current_identity["key"], protocol["cloud_job_keys"]["gram"])
            self.assertEqual(cloud.current_identity["observed_job_id"], "unvalidated-synthetic-job")
            with self.assertRaises(ValueError):
                cloud.run("gram", {}, {})
            with self.assertRaises(ValueError):
                cloud.inspect("gram")
            self.assertEqual(calls, ["inspect-key", "submit"])

    def test_terminal_keeps_unknown_identity_without_retry(self):
        with tempfile.TemporaryDirectory(prefix="pft_stop_") as directory:
            obj = supervisor.Supervisor.__new__(supervisor.Supervisor)
            obj.root = Path(directory)
            obj.protocol = {"run_id": "synthetic", "bounds": {"new_local_output_bytes": 33554432}}
            obj.freeze_sha = FREEZE
            obj.cloud = mock.Mock(current_identity={"key": "original-key", "job_id": "original-job"}, jobs=[])
            obj.completed_owners = []
            obj.ledger = mock.Mock(previous="a" * 64)
            obj.cost = lambda: {"synthetic_only": True}
            obj.pipeline = mock.Mock(side_effect=qualified.Stopped("unknown_no_retry"))
            with mock.patch("builtins.print"):
                code = obj.execute()
            self.assertEqual(code, 2)
            obj.pipeline.assert_called_once()
            result = wire.read_json(obj.root / "STOPPED.json")
            self.assertEqual(result["current_original_identity"], {"key": "original-key", "job_id": "original-job"})
            self.assertFalse(result["automatic_replay"])
            self.assertFalse((obj.root / "COMPLETED.json").exists())


if __name__ == "__main__":
    unittest.main()
