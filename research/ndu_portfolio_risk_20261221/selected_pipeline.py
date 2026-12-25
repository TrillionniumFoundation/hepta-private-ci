"""Qualify, train, cold-restore and diagnose under one frozen source bundle."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

from selected_covariance import run as covariance_run
from selected_train import run as training_run


def main():
    root = Path(__file__).parent
    names = ("test_selected_risk", "test_selected_risk_adversarial", "test_selected_state", "test_gradient_moments")
    suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    qualification = dict(modules=names, tests_run=result.testsRun, failures=len(result.failures),
                         errors=len(result.errors), passed=result.wasSuccessful())
    (root.parent / "QUALIFICATION.json").write_text(json.dumps(qualification, indent=2) + "\n")
    if not result.wasSuccessful():
        raise AssertionError("Frozen qualification failed; training was not started")
    training = training_run(root, root.parent / "training")
    completed = subprocess.run([sys.executable, "-B", str(root / "selected_restore.py")],
                               cwd=root, capture_output=True, check=False)
    (root.parent / "cold_stdout.log").write_bytes(completed.stdout)
    (root.parent / "cold_stderr.log").write_bytes(completed.stderr)
    cold_receipt = dict(exit_code=completed.returncode, child_waited=True,
                        stdout_sha256=hashlib.sha256(completed.stdout).hexdigest(),
                        stderr_sha256=hashlib.sha256(completed.stderr).hexdigest())
    (root.parent / "COLD_SUBPROCESS.json").write_text(json.dumps(cold_receipt, indent=2) + "\n")
    if completed.returncode != 0:
        raise RuntimeError("Fresh-process restoration failed")
    cold_result = json.loads((root.parent / "cold_restore" / "RESULT.json").read_text())
    if not cold_result["completed"] or len(cold_result["checks"]) != 3:
        raise RuntimeError("Fresh-process restoration is incomplete")
    covariance = covariance_run(root, root.parent / "covariance")
    summary = dict(schema="hepta.ndu.selected-risk-pipeline.v1", completed=True,
                   qualification=qualification, fits=len(training["fits"]),
                   new_model_updates=training["completed_model_updates"],
                   selected_model_updates=training["selected_model_updates"],
                   replay_model_updates=cold_result["replayed_model_updates"], covariance_inputs=covariance["inputs"],
                   covariance_parameters=covariance["parameters"],
                   covariance_gradient_max_error=covariance["mean_gradient_max_error"])
    (root.parent / "SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
