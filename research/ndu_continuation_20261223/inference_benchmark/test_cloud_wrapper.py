"""Offline payload/transport tests; the scientific benchmark is never invoked."""
import ast
import base64
import contextlib
import hashlib
import io
import json
import os
import runpy
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import build_cloud

ROOT = Path(__file__).resolve().parent


class Response(io.BytesIO):
    def __init__(self, raw, url):
        super().__init__(raw)
        self.url = url


class WrapperTests(unittest.TestCase):
    def test_deterministic_source_package_and_compile(self):
        with tempfile.TemporaryDirectory(prefix="ndu-wrapper-build-") as directory:
            directory = Path(directory)
            first = build_cloud.build(directory/"first.py", directory/"first.json")
            second = build_cloud.build(directory/"second.py", directory/"second.json")
            raw = (directory/"first.py").read_bytes()
            self.assertEqual(raw, (directory/"second.py").read_bytes())
            self.assertEqual(first["payload_sha256"], second["payload_sha256"])
            tree = ast.parse(raw)
            config, encoded = [ast.literal_eval(node.value) for node in tree.body[:2]]
            payload = base64.b64decode(encoded)
            self.assertEqual(hashlib.sha256(payload).hexdigest(), config["source_bundle_sha256"])
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(set(archive.namelist()), set(config["source_sha256"]))
                for name, expected in config["source_sha256"].items():
                    item = archive.read(name)
                    self.assertEqual(hashlib.sha256(item).hexdigest(), expected)
                    if name.endswith(".py"):
                        compile(item, name, "exec")
            compile(raw, "cloud_entry.py", "exec")

    def run_wrapper(self, directory, network, fake_module=None):
        previous = Path.cwd()
        stdout, stderr = io.StringIO(), io.StringIO()
        try:
            os.chdir(directory)
            with patch("urllib.request.urlopen", side_effect=network), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                if fake_module is None:
                    with self.assertRaises(SystemExit) as error:
                        runpy.run_path(str(ROOT/"cloud_entry.py"))
                    self.assertEqual(error.exception.code, 1)
                else:
                    with patch.dict(sys.modules, {"benchmark": fake_module}):
                        runpy.run_path(str(ROOT/"cloud_entry.py"))
        finally:
            os.chdir(previous)
        status = json.loads((directory/"execution_status.json").read_text())
        raw = (directory/"benchmark_results.zip").read_bytes()
        self.assertEqual(status["collected_archive_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(status["collected_archive_bytes"], len(raw))
        return status, raw

    def test_failed_download_preserves_explicit_diagnostics(self):
        with tempfile.TemporaryDirectory(prefix="ndu-wrapper-failure-") as directory:
            directory = Path(directory)
            def unavailable(*args, **kwargs):
                raise OSError("Deliberate offline wrapper test")
            status, raw = self.run_wrapper(directory, unavailable)
            self.assertFalse(status["completed"])
            self.assertEqual(status["artifact_kind"], "failure_diagnostics_only")
            self.assertEqual(status["exception"], "OSError")
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                self.assertIsNone(archive.testzip())
                inventory = json.loads(archive.read("partial_file_inventory.json"))
                self.assertTrue(inventory["partial_scientific_payload_not_in_this_diagnostic_archive"])
                self.assertIn("failure_traceback.txt", archive.namelist())

    def test_mocked_success_keeps_exact_scientific_archive(self):
        calls, produced = [], []
        def local_response(url, timeout):
            calls.append(url)
            path = (ROOT.parent/"evidence/confirmation/confirmation_results.zip" if url.endswith("confirmation_results.zip")
                    else ROOT.parent/"hia_gate"/url.rsplit("/", 1)[1])
            return Response(path.read_bytes(), url)
        def fake_run(confirmation_zip, hia_dir, output):
            # This stub deliberately performs no generation, scoring or array decode.
            output.mkdir()
            path = output/"benchmark_results.zip"
            with zipfile.ZipFile(path, "x") as archive:
                archive.writestr("synthetic_only.txt", "offline wrapper contract test\n")
            raw = path.read_bytes()
            produced.append(raw)
            return dict(archive=dict(name=path.name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()),
                results=dict(timed_paths=0, warmup_paths=0, semantic_gates={"synthetic_stub": True},
                             hia_same_policy_speed_comparison_valid=False))
        with tempfile.TemporaryDirectory(prefix="ndu-wrapper-success-") as directory:
            status, raw = self.run_wrapper(Path(directory), local_response, types.SimpleNamespace(run=fake_run))
            self.assertTrue(status["completed"])
            self.assertEqual(status["artifact_kind"], "complete_scientific_output")
            self.assertEqual(raw, produced[0])
            self.assertEqual(len(calls), 6)
            self.assertEqual(status["timed_path_count"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
