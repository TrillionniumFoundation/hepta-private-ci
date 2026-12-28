"""New admission/count gates only; no model load and no remote execution."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


launcher = load("precision_gate_launcher", HERE / "launch_diagnostic.py")
runner = load("precision_gate_runner", HERE / "run_diagnostic.py")
math_module = load("precision_gate_math", HERE.parent / "inverse_math.py")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def source_fixture(root):
    source = root / "full_parameter_inverse/precision_diagnostic"
    source.mkdir(parents=True)
    pins = {}
    for name in launcher.SOURCE_NAMES:
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = b"# mock dependency, never executed\n"
        if name == "run_diagnostic.py":
            raw = (b"import json,pathlib,sys\n"
                   b"assert 'torch' not in sys.modules and 'numpy' not in sys.modules\n"
                   b"out=pathlib.Path(sys.argv[sys.argv.index('--out')+1])\n"
                   b"receipt=json.loads((out/'SOURCE_ADMISSION.json').read_text())\n"
                   b"assert len(receipt['files'])==19 and receipt['verification_before_ml_interpreter_start']\n"
                   b"(out/'MOCK_CHILD.json').write_text(json.dumps({'admitted':True,'ml_imported':False}))\n")
        path.write_bytes(raw)
        pins[name] = digest(raw)
    raw = (json.dumps({"schema": "pft.precision-diagnostic.executable-source-freeze.v1",
                      "files": pins}, sort_keys=True) + "\n").encode()
    (source / "SOURCE_FREEZE.json").write_bytes(raw)
    return source, digest(raw)


def reference_fixture(root, dtype=np.float64):
    root.mkdir()
    (root / "JACOBIAN_BLOCKS").mkdir()
    block = np.arange(6, dtype=dtype).reshape(2, 3)
    file = root / "JACOBIAN_BLOCKS/0000.npy"
    with file.open("xb") as stream:
        np.save(stream, block, allow_pickle=False)
    parent = root / "PARENT_OBSERVATIONS.npz"
    with parent.open("xb") as stream:
        np.savez(stream, observation_contexts=np.ones((2, 128), dtype=np.int64),
                 observation_labels=np.array([285, 190], dtype=np.int64))
    def record(path):
        raw = path.read_bytes()
        return {"filename": str(path.relative_to(root)), "file_bytes": len(raw), "sha256": digest(raw)}
    result = {"complete": True, "parent_parameters_and_buffers_restored": True,
        "source_manifest_sha256": "f" * 64, "experiment": {
            "parent_artifact": record(parent), "jacobian_artifacts": [{
                **record(file), "name": "weight", "shape": list(block.shape),
                "array_sha256": math_module.array_sha(block)}],
            "F64_jacobian_bytes": block.nbytes, "state_identity": {"canonical_parameter_tensors": 1}}}
    raw = json.dumps(result, sort_keys=True).encode()
    (root / "FULL_PARAMETER_INVERSE_RESULT.json").write_bytes(raw)
    protocol = {"parent_result_filename": "FULL_PARAMETER_INVERSE_RESULT.json",
                "reference_result_sha256": digest(raw), "reference_source_freeze_sha256": "f" * 64}
    return protocol, file


class AdmissionTests(unittest.TestCase):
    def test_good_source_launches_one_isolated_mock_child_after_admission(self):
        with tempfile.TemporaryDirectory(prefix="pft-mode-gate-") as temporary:
            root = Path(temporary)
            source, freeze = source_fixture(root)
            output = root / "new_output"
            argv = ["launch", "--model", str(root/"model"), "--config", str(root/"config"),
                    "--inputs", str(root/"inputs"), "--reference-run", str(root/"reference"),
                    "--source-manifest-sha256", freeze, "--out", str(output)]
            with patch.object(launcher, "HERE", source), patch.object(sys, "argv", argv):
                self.assertEqual(launcher.main(), 0)
            self.assertTrue(json.loads((output/"MOCK_CHILD.json").read_text())["admitted"])
            self.assertEqual(json.loads((output/"LAUNCH_RESULT.json").read_text())["child_returncode"], 0)

    def test_changed_source_blocks_before_child_or_output_creation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, freeze = source_fixture(root)
            (source / "diagnose_modes.py").write_bytes(b"raise AssertionError('must not execute')\n")
            with patch.object(launcher.subprocess, "run") as child:
                with self.assertRaisesRegex(ValueError, "source changed"):
                    launcher.verify_bundle(source, freeze)
                child.assert_not_called()

    def test_reference_requires_file_and_array_identity_and_F64(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "reference"
            protocol, file = reference_fixture(root)
            _raw, _ref, blocks, _parent, receipt = runner.admit_reference(root, protocol, math_module)
            self.assertEqual(receipt["parameter_blocks"], 1)
            np.testing.assert_array_equal(blocks["weight"], np.arange(6).reshape(2, 3))
            file.write_bytes(file.read_bytes() + b"changed")
            with self.assertRaisesRegex(ValueError, "file SHA/size"):
                runner.admit_reference(root, protocol, math_module)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "reference"
            protocol, _file = reference_fixture(root, np.float32)
            with self.assertRaisesRegex(ValueError, "dtype/shape/array"):
                runner.admit_reference(root, protocol, math_module)

    def test_complete_requires_exact_eighteen_forwards_and_one_completed_jvp(self):
        protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        good = {"complete": True,
            "forward_totals": {"calls_started": 18, "calls_completed": 18,
                "prompts_started": 36, "input_token_visits_started": 4608},
            "counts": {"jvp": {"attempts": 1, "transform_calls_started": 1,
                "transform_calls_completed": 1, "model_forwards_started": 1,
                "model_forwards_completed": 1, "prompts_started": 2,
                "input_token_visits_started": 256}},
            "jvp": {"status": "evaluated"}}
        self.assertEqual(runner.validate_counts(good, protocol)["new_reverse_autograd_calls"], 0)
        cases = []
        for section, key, value in [
                ("forward_totals", "calls_started", 19),
                ("forward_totals", "calls_completed", 17),
                ("jvp_counts", "model_forwards_started", 2),
                ("jvp_counts", "transform_calls_completed", 0)]:
            bad = json.loads(json.dumps(good))
            target = bad["counts"]["jvp"] if section == "jvp_counts" else bad[section]
            target[key] = value
            cases.append(bad)
        unavailable = json.loads(json.dumps(good))
        unavailable["jvp"]["status"] = "unavailable"
        cases.append(unavailable)
        for bad in cases:
            with self.subTest(case=bad), self.assertRaises(ValueError):
                runner.validate_counts(bad, protocol)
        unavailable["complete"] = False
        unavailable["counts"]["jvp"]["transform_calls_completed"] = 0
        self.assertEqual(runner.validate_counts(unavailable, protocol)["jvp"]["attempts"], 1)

    def test_current_bundle_has_exact_twenty_admitted_files_and_old_dependencies(self):
        deployment = json.loads((HERE / "deployment/DEPLOYMENT_MANIFEST.json").read_text())
        archive_path = Path("/tmp/pft_53fa14228509_precision_deployment_v1") / deployment["archive"]["name"]
        raw = archive_path.read_bytes()
        self.assertEqual(digest(raw), deployment["archive"]["sha256"])
        self.assertEqual(len(raw), deployment["archive"]["bytes"])
        with zipfile.ZipFile(io.BytesIO(raw)) as archive, tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(len(archive.namelist()), 20)
            self.assertEqual(set(archive.namelist()), set(deployment["files"]))
            root = Path(temporary)
            template = json.loads((HERE / "deployment/LAUNCH_ARGV_TEMPLATE.json").read_text())
            destination = root / "new_bundle"
            script = template["extract_argv"][-1].replace(repr(template["upload_target"]), repr(str(archive_path)))
            script = script.replace(repr(deployment["remote_bundle"]), repr(str(destination)))
            command = [sys.executable, "-I", "-B", "-c", script]
            unpacked = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(unpacked.returncode, 0, unpacked.stderr)
            refused_retry = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertNotEqual(refused_retry.returncode, 0)
            self.assertIn("fresh destination required", refused_retry.stderr)
            for name, metadata in deployment["files"].items():
                content = archive.read(name)
                self.assertEqual(digest(content), metadata["sha256"])
                self.assertEqual(len(content), metadata["bytes"])
                self.assertEqual((destination / name).read_bytes(), content)
            source = destination / "full_parameter_inverse/precision_diagnostic"
            receipt = launcher.verify_bundle(source, deployment["source_freeze_sha256"])
            self.assertEqual(len(receipt["files"]), 19)
            self.assertEqual(sum(name.startswith("../../calibration_forward/")
                                 for name in receipt["files"]), 5)
            original = json.loads((source.parent / "SOURCE_FREEZE.json").read_text())
            for name, expected in original["files"].items():
                self.assertEqual(digest((source.parent / name).read_bytes()), expected)

    def test_compact_result_references_details_relative_to_top_output(self):
        diagnostic = {"status": "completed", "complete": True, "points": {"a": {
            "epsilon": 0.001, "sign": 1, "mode_accounting": {"vectors": {}},
            "installation": {"per_parameter": ["large tensor detail"]},
            "installation_details_artifact": {"filename": "INSTALLATION_DETAILS/a.json",
                "sha256": "b"*64, "file_bytes": 123}, "parent_restored": True}}}
        small = runner.compact_diagnostic(diagnostic)
        self.assertEqual(small["points"]["a"]["installation_details_artifact"]["filename"],
                         "diagnostic/INSTALLATION_DETAILS/a.json")
        self.assertNotIn("installation", small["points"]["a"])
        self.assertNotIn("large tensor detail", json.dumps(small))


if __name__ == "__main__":
    unittest.main()

