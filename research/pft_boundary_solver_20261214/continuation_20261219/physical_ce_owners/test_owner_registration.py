"""Actual controller init with synthetic metadata only; no worker, data or cloud."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
TRANSPORT = HERE.parent / "physical_ce_transport"
NEW_OWNER = "colab:pft-ce-ray-53fa14228509-cloud-v3"


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def invoke_init(directory, science, guard, owner):
    """Only exercise admission/request creation; no packet contains real arrays."""
    protocol = json.loads((science / "PROTOCOL.json").read_bytes())
    freeze_raw = (science / "SOURCE_FREEZE.json").read_bytes()
    freeze_sha, manifest = digest(freeze_raw), json.loads(freeze_raw)
    profile = protocol["problems"]["colab_bounded"]
    core = {key: profile[key] for key in ("training_rows", "protection_rows", "classes")}
    core.update({key: protocol["training"]["dimensions"][key]
                 for key in ("features", "vocabulary")})
    core.update({key: protocol[key] for key in
                 ("beta", "rho", "gap_tolerance", "max_iterations", "alpha_domain")})
    core.update({"profile": profile["id"], "calibration_loaded": False,
                 "final_data_loaded": False, "source_freeze_sha256": freeze_sha,
                 "executed_source_sha256": {key: manifest["files"][key]
                                             for key in ("wire.py", "owner_worker.py")},
                 "source_training_sha256": protocol["training"]["sha256"],
                 "synthetic_contract_metadata_only": True})
    problem = {"schema": "pft.physical-ce.problem.v1", "context": core,
               "context_sha256": digest(canonical(core)),
               "packets": {"0": {"sha256": "a" * 64, "bytes": 1},
                           "1": {"sha256": "b" * 64, "bytes": 1}}}
    problem_raw = canonical(problem)
    problem_path = directory / "SYNTHETIC_PROBLEM.json"
    problem_path.write_bytes(problem_raw)
    output = directory / "controller"
    command = [sys.executable, "-I", "-B", str(guard), "--source-root", str(science),
               "--source-freeze-sha256", freeze_sha, "--script", "coordinator.py", "--",
               "init", "--root", str(output), "--problem", str(problem_path),
               "--problem-sha256", digest(problem_raw), "--run-id", "SYNTHETIC_OWNER_REGISTRATION",
               "--owner0", "rog", "--owner1", owner, "--source-freeze-sha256", freeze_sha]
    completed = subprocess.run(command, capture_output=True, timeout=10, check=False)
    return completed, output


class OwnerRegistrationTests(unittest.TestCase):
    def test_new_pair_passes_actual_frozen_controller_init(self):
        with tempfile.TemporaryDirectory(prefix="pft_owner_contract_") as temporary:
            completed, output = invoke_init(Path(temporary).resolve(), HERE,
                                             TRANSPORT / "verified_entry.py", NEW_OWNER)
            self.assertEqual(completed.returncode, 0, completed.stderr.decode())
            result = json.loads(completed.stdout)
            self.assertFalse(result["complete"])
            self.assertEqual(result["next"]["waiting_owner"], 0)
            self.assertEqual(result["next"]["alpha_hex"], float(0).hex())
            run = json.loads((output / "RUN.json").read_bytes())
            self.assertEqual(run["owners"], {"0": "rog", "1": NEW_OWNER})
            self.assertEqual(set(path.name for path in output.iterdir()),
                             {"RUN.json", "PROBLEM.json", "round_000_request.json"})

    def test_old_v3_rejects_same_new_pair_before_creating_controller(self):
        with tempfile.TemporaryDirectory(prefix="pft_owner_old_contract_") as temporary:
            completed, output = invoke_init(Path(temporary).resolve(),
                HERE / "version_history/v3",
                TRANSPORT / "version_history/v6/verified_entry.py", NEW_OWNER)
            self.assertEqual(completed.returncode, 1)
            self.assertTrue(completed.stderr.endswith(b"ValueError: unregistered owner pair\n"))
            self.assertFalse(output.exists())

    def test_new_protocol_does_not_alias_old_or_unknown_cloud_origins(self):
        for owner in ("colab:pft-ce-ray-53fa14228509-cloud-v2",
                      "colab:pft-ce-ray-53fa14228509-cloud-v4"):
            with self.subTest(owner=owner), tempfile.TemporaryDirectory(prefix="pft_owner_bad_contract_") as temporary:
                completed, output = invoke_init(Path(temporary).resolve(), HERE,
                                                 TRANSPORT / "verified_entry.py", owner)
                self.assertEqual(completed.returncode, 1)
                self.assertTrue(completed.stderr.endswith(b"ValueError: unregistered owner pair\n"))
                self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
