"""Offline wrapper checks; scientific pilot calls are replaced by a stub."""
import ast
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import build_pilot_cloud

ROOT = Path(__file__).resolve().parent
REFERENCE_ROOT = Path(os.environ.get("HEPTA_PILOT_REFERENCE_ROOT",
    "/mnt/data/hepta_ndu_54bd/hcsn_phase_sources"))


class Response(io.BytesIO):
    def __init__(self, raw, url):
        super().__init__(raw)
        self.url = url


class PilotWrapperTests(unittest.TestCase):
    def test_deterministic_build_and_embedded_source_identities(self):
        with tempfile.TemporaryDirectory(prefix="hcsn-pilot-build-test-") as directory:
            directory = Path(directory)
            first = build_pilot_cloud.build(directory/"first.py", directory/"first.json")
            second = build_pilot_cloud.build(directory/"second.py", directory/"second.json")
            raw = (directory/"first.py").read_bytes()
            self.assertEqual(raw, (directory/"second.py").read_bytes())
            self.assertEqual(first["payload_sha256"], second["payload_sha256"])
            config, encoded = [ast.literal_eval(node.value) for node in ast.parse(raw).body[:2]]
            bundle = base64.b64decode(encoded)
            self.assertEqual(hashlib.sha256(bundle).hexdigest(), config["source_bundle_sha256"])
            with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(set(archive.namelist()), set(config["source_sha256"]))
                for name, identity in config["source_sha256"].items():
                    value = archive.read(name)
                    self.assertEqual(hashlib.sha256(value).hexdigest(), identity)
                    if name.endswith(".py"):
                        compile(value, name, "exec")
            compile(raw, "pilot_cloud_entry.py", "exec")

    def run_wrapper(self, directory, network, fake_pilot=None):
        previous, old_path, old_argv = Path.cwd(), sys.path[:], sys.argv[:]
        bytecode, execute = sys.dont_write_bytecode, runpy.run_path
        try:
            os.chdir(directory)
            with patch("urllib.request.urlopen", side_effect=network), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                if fake_pilot is None:
                    with self.assertRaises(SystemExit) as error:
                        execute(str(ROOT/"pilot_cloud_entry.py"))
                    self.assertEqual(error.exception.code, 1)
                else:
                    with patch("runpy.run_path", side_effect=fake_pilot):
                        execute(str(ROOT/"pilot_cloud_entry.py"))
        finally:
            os.chdir(previous)
            sys.path[:], sys.argv[:], sys.dont_write_bytecode = old_path, old_argv, bytecode
        status = json.loads((directory/"execution_status.json").read_text())
        raw = (directory/"hcsn_train_cost_pilot.zip").read_bytes()
        self.assertEqual(status["collected_archive_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(status["collected_archive_bytes"], len(raw))
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            self.assertIsNone(archive.testzip())
            manifest = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
            self.assertEqual(set(archive.namelist()), set(manifest)|{"FILE_MANIFEST.json"})
            for name, identity in manifest.items():
                value = archive.read(name)
                self.assertEqual(len(value), identity["bytes"])
                self.assertEqual(hashlib.sha256(value).hexdigest(), identity["sha256"])
        return status, raw

    def test_failed_download_keeps_complete_small_diagnostics(self):
        def unavailable(*args, **kwargs):
            raise OSError("Deliberate offline pilot-wrapper test")
        with tempfile.TemporaryDirectory(prefix="hcsn-pilot-failure-test-") as directory:
            status, raw = self.run_wrapper(Path(directory), unavailable)
            self.assertFalse(status["completed"])
            self.assertFalse(status["pilot_entered"])
            self.assertEqual(status["artifact_kind"], "incomplete_pilot_diagnostics")
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                self.assertIn("failure_traceback.txt", archive.namelist())
                self.assertIn("source/pilot_train_cost.py", archive.namelist())

    def test_mocked_success_retains_raw_report_sources_environment(self):
        calls, entered = [], []
        archive_path = ROOT.parent/"ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip"
        protocol = json.loads((ROOT/"PILOT_CLOUD_PROTOCOL.json").read_text())
        with zipfile.ZipFile(archive_path) as archive:
            manifest = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
        def local_response(url, timeout):
            calls.append(url)
            path = archive_path if url.endswith("confirmation_results.zip") else REFERENCE_ROOT/url.split("/tools/hcsn/", 1)[1]
            return Response(path.read_bytes(), url)
        def fake_pilot(path, run_name):
            entered.append(path)
            self.assertEqual(run_name, "__main__")
            self.assertTrue(path.endswith("pilot_train_cost.py"))
            output = Path(sys.argv[sys.argv.index("--output")+1])
            timings = {mode: [dict(repetition=i, rows=16, wall_seconds=factor*(i+1),
                                  cpu_seconds=factor*(i+1)*0.9) for i in range(3)]
                       for mode, factor in (("forward", 0.01), ("forward_and_backward", 0.02))}
            report = dict(schema="hepta.ndu.hcsn-bridge.train-cost-pilot.v1", rows=16,
                generator_seed=1103, fixed_k=4, repetitions=3, warmup_rows=2,
                no_parameter_update=True, no_validation_test_or_outcome_selection=True,
                archive_sha256=protocol["archive"]["sha256"],
                read_members={name:manifest[name] for name in protocol["decoded_members"]},
                source_sha256={name:protocol["pilot_source_sha256"][name] for name in
                               ("bridge.py", "source_loader.py", "pilot_train_cost.py", "SOURCE_MANIFEST.json")},
                row_ids=list(range(16)), measurements=timings,
                median_seconds_per_row={mode:items[1]["wall_seconds"]/16 for mode, items in timings.items()},
                fixed_candidate_budget_estimate={"synthetic_fixture_only": True})
            output.write_text(json.dumps(report)+"\n")
            print("Synthetic wrapper test; scientific pilot not invoked.")
            return {}
        with tempfile.TemporaryDirectory(prefix="hcsn-pilot-success-test-") as directory:
            status, raw = self.run_wrapper(Path(directory), local_response, fake_pilot)
            self.assertTrue(status["completed"])
            self.assertTrue(status["pilot_report_verified"])
            self.assertFalse(status["scientific_training_started"])
            self.assertEqual(len(calls), 4)
            self.assertEqual(len(entered), 1)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                self.assertIn("train_cost_pilot.json", archive.namelist())
                self.assertIn("environment_before.json", archive.namelist())
                self.assertIn("environment_after.json", archive.namelist())
                self.assertIn("PILOT_RUN_RECEIPT.json", archive.namelist())
                self.assertNotIn("confirmation_results.zip", archive.namelist())
                self.assertTrue(archive.read("pilot_stdout.txt").startswith(b"Synthetic wrapper test"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
