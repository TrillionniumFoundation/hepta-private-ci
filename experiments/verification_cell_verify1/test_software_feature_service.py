"""Protocol boundaries only. No artificial backend is substituted for Qwen."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from .software_feature_service import BASIS_SCHEMA, FEATURE_SEMANTICS, REQUEST_SCHEMA, read_basis, unique_object, validate_basis, validate_request


def basis_fixture():
    return dict(schema=BASIS_SCHEMA, base_sha256="a" * 64, feature_width=1024, feature_semantics=FEATURE_SEMANTICS,
        encoder_identity=dict(model_repository="authored-unit-fixture-not-a-model", model_revision="b" * 40,
            weight_files={"model.safetensors": "c" * 64}, tokenizer_sha256="d" * 64,
            prompt_template_sha256="e" * 64, hidden_layer=-1,
            normalization="none; final prompt token float32; no train/test shared whitening", backend_sha256="f" * 64))


def request_fixture():
    view = dict(schema="hepta.software-view.v1", context="numeric", specification="Return x plus one.", source="def solve(x): return x + 1")
    return dict(schema=REQUEST_SCHEMA, request_id="unit-public-boundary", candidates=[
        dict(candidate_id="left", view=view), dict(candidate_id="right", view={**view, "source": "def solve(x): return x + 2"})])


class FeatureOnlyBoundaryTests(unittest.TestCase):
    def test_basis_refuses_heads_calibration_or_another_feature_transform(self):
        basis = basis_fixture()
        self.assertEqual(validate_basis(basis), basis)
        for name in ("heads", "calibration", "training_data_sha256"):
            with self.assertRaises(ValueError):
                validate_basis({**basis, name: []})
        for name, value in (("feature_width", 1023), ("feature_semantics", "projected")):
            with self.assertRaises(ValueError):
                validate_basis({**basis, name: value})
        changed = copy.deepcopy(basis)
        changed["encoder_identity"]["hidden_layer"] = 0
        with self.assertRaises(ValueError):
            validate_basis(changed)

    def test_request_refuses_targets_cross_task_and_duplicate_identity(self):
        request = request_fixture()
        self.assertEqual(validate_request(request), request)
        for name in ("target", "outcome", "risk", "split"):
            changed = copy.deepcopy(request)
            changed["candidates"][0]["view"][name] = "forbidden"
            with self.assertRaises(ValueError):
                validate_request(changed)
        changed = copy.deepcopy(request)
        changed["candidates"][1]["view"]["specification"] += " Another task."
        with self.assertRaises(ValueError):
            validate_request(changed)
        changed = copy.deepcopy(request)
        changed["candidates"][1]["candidate_id"] = "left"
        with self.assertRaises(ValueError):
            validate_request(changed)
        with self.assertRaises(ValueError):
            json.loads('{"schema":"one","schema":"two"}', object_pairs_hook=unique_object)

    def test_pinned_original_basis_bytes_and_actual_invalid_child_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "basis.json"
            raw = json.dumps(basis_fixture()).encode()
            path.write_bytes(raw)
            sha = hashlib.sha256(raw).hexdigest()
            self.assertEqual(read_basis(path, sha), basis_fixture())
            path.write_bytes(raw+b" ")
            with self.assertRaises(ValueError):
                read_basis(path, sha)
            path.write_bytes(raw)
            request = {**request_fixture(), "targets": [False, True]}
            process = subprocess.run([sys.executable, "-B", "-m", "experiments.verification_cell_verify1.software_feature_service",
                "--directory", str(root / "attempt"), "--session-id", "unit-refused", "--assets", str(root / "never-read-assets"),
                "--assets-sha", "a" * 64, "--basis", str(path), "--basis-sha", sha, "--device", "cpu"],
                input=json.dumps(request).encode()+b"\n", capture_output=True, timeout=10, check=False)
            self.assertEqual(process.returncode, 1)
            self.assertEqual(json.loads(process.stdout)["status"], "FAILED")
            self.assertFalse((root / "attempt").exists())


if __name__ == "__main__":
    unittest.main()
