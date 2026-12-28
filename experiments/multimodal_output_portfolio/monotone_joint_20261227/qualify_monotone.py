"""Independent analytic/negative controls for bounded full-training Armijo."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

for _variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_variable] = "1"

import numpy as np

from monotone_method import FullBatchMoment, improve


class Quadratic:
    def __init__(self, diagonal=(1.0, 20.0), wrong_gradient=False, domain_guard=False, fail_after=None):
        self.diagonal = np.asarray(diagonal, np.float64)
        self.wrong_gradient, self.domain_guard, self.fail_after = wrong_gradient, domain_guard, fail_after
        self.gradient_calls, self.value_calls = 0, 0

    def exact(self, parameters):
        x = parameters["theta"]
        return 1.0 + 0.5 * math.fsum(float(d * v * v) for d, v in zip(self.diagonal, x))

    def value(self, parameters):
        self.value_calls += 1
        if self.domain_guard and parameters["theta"][0] < 0:
            raise FloatingPointError("Synthetic trial lies outside the permitted domain")
        return self.exact(parameters)

    def value_gradient(self, parameters):
        self.gradient_calls += 1
        if self.fail_after is not None and self.gradient_calls > self.fail_after:
            raise RuntimeError("Injected current-point failure after an accepted checkpoint")
        sign = -1.0 if self.wrong_gradient else 1.0
        return self.exact(parameters), {"theta": sign * self.diagonal * parameters["theta"]}


def qualify(contract):
    tests = []

    class PerRowRegression:
        def __init__(self):
            self.calls = []

        def batch_objective(self, parameters, inputs, target, label, margin, objective, derivatives):
            if objective != "moment":
                raise AssertionError("Unexpected synthetic objective")
            residual = inputs @ parameters["theta"] - target
            moment = 1.0 + 0.5 * residual * residual
            self.calls.append({"rows": len(inputs), "derivatives": derivatives})
            gradient = {"theta": inputs.T @ residual / len(inputs)} if derivatives else None
            return float(moment.mean()), gradient, {"moment": moment}

    inputs = np.column_stack((np.ones(35), np.arange(35) / 7.0)).astype(np.float64)
    target = np.sin(np.arange(35) * 0.3)
    target[-3:] += 4.0
    data = {"id": np.arange(35), "x": inputs, "target": target, "label": np.zeros(35, np.int64)}
    theta = {"theta": np.asarray([0.3, -0.4], np.float64)}
    regression = PerRowRegression()
    oracle = FullBatchMoment(regression, data, 0.0, 32)
    value, gradient = oracle.value_gradient(theta)
    residual = inputs @ theta["theta"] - target
    independent_value = math.fsum(1.0 + 0.5 * float(r * r) for r in residual) / 35
    independent_gradient = np.asarray([math.fsum(float(inputs[row, j] * residual[row])
                                                for row in range(35)) / 35 for j in range(2)])
    value_error = abs(value - independent_value)
    gradient_error = float(np.max(np.abs(gradient["theta"] - independent_gradient)))
    if value_error > 2e-14 or gradient_error > 2e-14:
        raise AssertionError("Unequal final chunk was not weighted by its row count")
    wrong_equal_batch_average = 0.5 * ((1.0 + 0.5 * residual[:32] ** 2).mean()
                                       + (1.0 + 0.5 * residual[32:] ** 2).mean())
    if abs(wrong_equal_batch_average - independent_value) < 0.1:
        raise AssertionError("The unequal-chunk negative control does not discriminate")
    collected_value, collected_rows = oracle.value_rows(theta)
    if abs(collected_value - value) > 2e-14 or not np.allclose(collected_rows["moment"], 1.0 + 0.5 * residual ** 2,
                                                           atol=2e-14, rtol=0):
        raise AssertionError("Full row collection/order differs from the independent vector")
    if [call["rows"] for call in regression.calls] != [32, 3, 32, 3]:
        raise AssertionError("The final partial chunk was skipped or padded")
    tests.append({"test": "weighted_complete_population", "rows": 35, "chunk_rows": [32, 3],
                  "value_error": value_error, "gradient_error": gradient_error,
                  "wrong_equal_batch_weight_value_error": abs(wrong_equal_batch_average - independent_value),
                  "work": oracle.dense_ledger(), "passed": True})

    initial = {"theta": np.asarray([1.0, 1.0], np.float64)}
    original = initial["theta"].copy()
    quadratic, saved, gradients, events = Quadratic(), [], [], []
    answer = improve(initial, quadratic.exact(initial), quadratic, contract, events.append,
                     lambda iteration, g: gradients.append((iteration, g["theta"].copy())),
                     lambda step, p: saved.append((step, p["theta"].copy())))
    exact_values = [quadratic.exact(initial)] + [quadratic.exact({"theta": p}) for _, p in saved]
    if answer["accepted_steps"] < 2 or not any(e.get("event") == "trial" and not e["accepted"] for e in events):
        raise AssertionError("Positive control failed to exercise acceptance and backtracking")
    if not all(b < a - contract["minimum_strict_moment_decrease"] for a, b in zip(exact_values, exact_values[1:])):
        raise AssertionError("Independent quadratic values did not strictly decrease")
    independent_current = original.copy()
    independent_gradient, independent_current_value = None, exact_values[0]
    maximum_trial_error = 0.0
    for event in events:
        if event["event"] == "full_gradient":
            independent_gradient = quadratic.diagonal * independent_current
            if abs(event["gradient_norm"] - float(np.linalg.norm(independent_gradient))) > 2e-13:
                raise AssertionError("Recorded gradient norm differs from the analytic gradient")
        elif event["event"] == "trial":
            independent_trial = independent_current - event["step"] * independent_gradient
            independent_trial_value = quadratic.exact({"theta": independent_trial})
            independent_rhs = (independent_current_value - contract["armijo_c"] * event["step"]
                               * math.fsum(float(g * g) for g in independent_gradient))
            maximum_trial_error = max(maximum_trial_error, abs(event["trial_moment"] - independent_trial_value))
            should_accept = (independent_trial_value <= independent_rhs and independent_trial_value
                             < independent_current_value - contract["minimum_strict_moment_decrease"])
            if event["accepted"] != should_accept or abs(event["armijo_rhs"] - independent_rhs) > 2e-13:
                raise AssertionError("Trial does not match the independent analytic Armijo decision")
            if event["accepted"]:
                independent_current, independent_current_value = independent_trial, independent_trial_value
    if maximum_trial_error > 2e-12 or not np.array_equal(independent_current, answer["parameters"]["theta"]):
        raise AssertionError("Backtracking did not restart each trial at the same current point")
    if not np.array_equal(initial["theta"], original) or answer["parameters"]["theta"].flags.writeable:
        raise AssertionError("Initial data were modified or retained parameters are writable")
    if len(gradients) != quadratic.gradient_calls or len(saved) != answer["accepted_steps"]:
        raise AssertionError("Gradient/checkpoint retention missed a completed step")
    tests.append({"test": "analytic_positive_quadratic", "initial_value": exact_values[0],
                  "final_value": exact_values[-1], "accepted_steps": len(saved),
                  "trial_calls": quadratic.value_calls, "maximum_independent_trial_value_error": maximum_trial_error,
                  "status": answer["status"], "passed": True})

    stationary = Quadratic()
    zero = {"theta": np.zeros(2, np.float64)}
    answer = improve(zero, 1.0, stationary, contract)
    if answer["status"] != "gradient_tolerance" or answer["accepted_steps"] or stationary.value_calls:
        raise AssertionError("Stationary point did not stop without trial work")
    tests.append({"test": "stationary_retention", "passed": True})

    wrong = Quadratic(diagonal=(2.0,), wrong_gradient=True)
    point = {"theta": np.asarray([1.0], np.float64)}
    answer = improve(point, wrong.exact(point), wrong, contract)
    if (answer["status"] != "no_acceptable_step" or answer["accepted_steps"]
            or wrong.value_calls != contract["maximum_trials_per_iteration"]
            or not np.array_equal(answer["parameters"]["theta"], point["theta"])):
        raise AssertionError("Ascent-direction negative control escaped strict full-objective rejection")
    tests.append({"test": "wrong_gradient_negative_control", "rejected_trials": wrong.value_calls, "passed": True})

    guarded = Quadratic(diagonal=(2.0,), domain_guard=True)
    answer = improve(point, guarded.exact(point), guarded, contract)
    failures = [e for e in answer["history"] if e["event"] == "trial" and e["rejection_failure"]]
    if not failures or answer["accepted_steps"] != 1 or not np.array_equal(answer["parameters"]["theta"], [0.0]):
        raise AssertionError("Nonfinite-domain trial did not backtrack to a valid improvement")
    tests.append({"test": "nonfinite_trial_backtracking", "recorded_failures": len(failures), "passed": True})

    injected, retained, progress = Quadratic(fail_after=1), [], []
    try:
        improve(initial, injected.exact(initial), injected, contract, progress.append,
                save_candidate=lambda step, p: retained.append((step, p["theta"].copy())))
    except RuntimeError as error:
        if not retained or not any(event["event"] == "accepted" for event in progress):
            raise AssertionError("Unexpected failure lost the earlier completed checkpoint/progress") from error
    else:
        raise AssertionError("Injected unexpected failure was hidden")
    tests.append({"test": "unexpected_failure_keeps_prior_callbacks", "accepted_checkpoints": len(retained), "passed": True})

    class FailingTrial(Quadratic):
        def value(self, parameters):
            raise RuntimeError("Injected non-FloatingPointError trial failure")

    failing_trial, progress = FailingTrial(), []
    try:
        improve(initial, failing_trial.exact(initial), failing_trial, contract, progress.append)
    except RuntimeError:
        event = progress[-1]
        if (event["event"] != "trial_started" or event["iteration"] != 0
                or event["exponent"] != 0 or event["step"] != contract["initial_step"]):
            raise AssertionError("Unexpected trial failure lost its exact iteration/exponent/step")
    else:
        raise AssertionError("Unexpected trial exception was hidden")
    tests.append({"test": "unexpected_trial_failure_keeps_attempt_identity", "passed": True})

    with tempfile.TemporaryDirectory(prefix="ndu_monotone_failure_") as temporary:
        root = Path(temporary)
        output = root / "failure_receipt"
        process = subprocess.run([sys.executable, str(Path(__file__).with_name("train_monotone.py")),
                                  "--collections", str(root / "missing_collections"), "--train", str(root / "missing_train.npz"),
                                  "--seed", "1103", "--output", str(output)], capture_output=True, text=True, timeout=30)
        failure = json.loads((output / "FAILED_RUN.json").read_text())
        if (process.returncode == 0 or failure["phase"] != "source_identity" or failure["error_type"] != "FileNotFoundError"
                or failure["completed_work"] is not None or failure["new_evaluation_data_read"]):
            raise AssertionError("Driver failed to preserve a pre-science missing-input receipt")
        if (output / "CANDIDATE_SEAL.json").exists():
            raise AssertionError("A failed driver emitted a scientific completion seal")
    tests.append({"test": "driver_pre_science_failure_receipt", "phase": failure["phase"], "passed": True})
    return tests


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).parent
    sources = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
               for name in ("monotone_method.py", "train_monotone.py", "qualify_monotone.py", "PROTOCOL.json")}
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    tests = qualify(protocol["optimizer"])
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump({"schema": "hepta.ndu.monotone-independent-qualification.v1", "source_sha256": sources,
                   "tests": tests, "all_passed": all(test["passed"] for test in tests),
                   "scope": "Synthetic analytic and negative controls; no original training fitting and no evaluation inputs read",
                   "numpy": np.__version__}, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"tests": len(tests), "all_passed": True, "output": str(args.output)}))
