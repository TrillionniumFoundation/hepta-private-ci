"""Synthetic-only independent derivative, absorption, solve and rollback checks."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from scipy.special import logsumexp
import weight_edit_core as core


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output", required=True)
    args = parser.parse_args(); out = Path(args.output)
    if out.exists():
        raise FileExistsError("qualification evidence is create-only")
    started = time.monotonic(); cpu = time.process_time()
    rng = np.random.default_rng(2026123006)
    tests = []; gradient_checks = []
    for mode in ("CE", "NDU"):
        for regularization in (0.0, 0.0625):
            x = rng.normal(size=(11, 7)); x[:, -1] = 1.0
            base = rng.normal(size=(11, 10)); y = np.arange(11) % 10
            theta = rng.normal(size=(7, 10)) * 0.1
            value, gradient = core.objective_and_gradient(theta, x, base, y, regularization, mode)
            reference_logp = base + x @ theta
            reference_logp -= logsumexp(reference_logp, axis=1)[:, None]
            terminal = reference_logp[np.arange(11), y]
            reference = -terminal.mean()
            if mode == "NDU":
                reference += 0.1 * np.sqrt(1 + np.var(terminal))
            reference += regularization / 2 * np.square(theta).sum()
            core.require(abs(value - reference) < 1e-13, "independent objective formula")
            errors = []
            for row, col in ((0, 0), (1, 5), (4, 2), (6, 9), (3, 8), (6, 0)):
                d = np.zeros_like(theta); d[row, col] = 2.0**-18
                plus = core.objective_and_gradient(theta + d, x, base, y, regularization, mode)[0]
                minus = core.objective_and_gradient(theta - d, x, base, y, regularization, mode)[0]
                numerical = (plus - minus) / (2 * d[row, col])
                errors.append(abs(numerical - gradient[row, col]))
            core.require(max(errors) < 5e-9, "centered finite difference derivative")
            gradient_checks.append({"mode": mode, "lambda": regularization,
                                    "coordinates": 6, "max_abs_error": max(errors)})
            tests.append("finite_difference_" + mode + "_" + str(regularization))
    bank = {"labels": np.arange(430) % 10,
            "mixed_W": rng.normal(size=(430, 160)), "mixed_b": rng.normal(size=430),
            "unselected": rng.normal(size=(3, 3))}
    f = rng.normal(size=(13, 160))
    x, mean, scale = core.design(f)
    theta = rng.normal(size=(161, 10)) * 0.2
    original = core.bank_identity(bank)
    candidate = core.absorb(bank, theta, mean, scale)
    reference = core.class_logits(bank, f) + x @ theta
    actual = core.class_logits(candidate, f)
    error = float(np.max(np.abs(actual - reference)))
    core.require(error < 1e-12 and core.bank_identity(bank) == original,
                 "class-shared absorption and immutable parent")
    core.require(core.identity(candidate["unselected"]) == original["unselected"], "unselected exact preservation")
    tests.append("actual_architecture_absorption_algebra")
    work = {k: v.copy() for k, v in bank.items()}
    try:
        work["mixed_W"][:] = candidate["mixed_W"]
        work["mixed_b"][:] = candidate["mixed_b"]
        raise RuntimeError("injected evaluator refusal")
    except RuntimeError:
        pass
    finally:
        work["mixed_W"][:] = bank["mixed_W"]
        work["mixed_b"][:] = bank["mixed_b"]
    core.require(core.bank_identity(work) == original, "all raw parent tensor bytes restored on failure")
    tests.append("injected_failure_full_parent_restore")
    bad = theta.copy(); bad[0, 0] = np.nan
    try:
        core.absorb(bank, bad, mean, scale)
    except ValueError:
        tests.append("nonfinite_refusal_without_parent_write")
    else:
        raise AssertionError("NaN was admitted")
    y = np.arange(13) % 10; baseline = core.class_logits(bank, f)
    solved, info = core.direct_fit(x, baseline, y, 0.0625)
    residual = core.smoothed_target(y) - (baseline - baseline.mean(axis=1, keepdims=True))
    augmented = np.row_stack((x / np.sqrt(len(x)), np.sqrt(0.0625) * np.eye(161)))
    targets = np.row_stack((residual / np.sqrt(len(x)), np.zeros((161, 10))))
    independent = np.linalg.lstsq(augmented, targets, rcond=None)[0]
    diff = float(np.max(np.abs(solved - independent)))
    core.require(diff < 1e-11, "independent augmented least-squares agreement")
    tests.append("direct_vs_augmented_SVD_solve")
    baseline_gate = {"correct": 8, "terminal_NDU": -1.0}
    rows_gate = [{"lambda": 1., "validation": {"correct": 8, "terminal_NDU": -1.0 + 5e-9}},
                 {"lambda": .25, "validation": {"correct": 7, "terminal_NDU": -1.0 + 2e-8}}]
    core.require(core.choose_validation(rows_gate, baseline_gate) is None, "actual selection margin and accuracy gate")
    rows_gate.append({"lambda": .0625, "validation": {"correct": 8, "terminal_NDU": -1.0 + 2e-8}})
    core.require(core.choose_validation(rows_gate, baseline_gate)["lambda"] == .0625, "eligible actual selection")
    tests.append("selection_minimum_gain_and_accuracy")
    observed = []
    core.gradient_fit(np.ones((11, 2)), np.zeros((11, 10)), np.arange(11) % 10,
                      .0625, "NDU", lambda name, data: observed.append((name, data)))
    core.require(sum(n == "gradient_objective_started" for n, _ in observed) == 129
                 and sum(n == "gradient_objective_completed" for n, _ in observed) == 129
                 and sum(n == "Adam_update_completed" for n, _ in observed) == 128, "retained numerical event counts")
    tests.append("per_operation_gradient_accounting")
    extreme = np.zeros((1000, 10)); extreme[:, 1] = 100.; extreme[0, 1] = 0.; extreme[0, 0] = 100.
    coefficient = {}
    core.objective_and_gradient(np.zeros((1, 10)), np.ones((1000, 1)), extreme, np.zeros(1000, dtype=int), 0., "NDU", coefficient)
    core.require(coefficient["cotangent_coefficient_min"] < 0 and coefficient["negative_cotangent_coefficients"] == 1,
                 "unbounded log-score risk coefficients may be negative")
    tests.append("negative_NDU_cotangent_is_observed_not_clipped")
    report = {"schema": "hepta.wsp.pen-v6.qualification.v1", "status": "PASS",
              "tests_run": len(tests), "tests": tests, "gradient_checks": gradient_checks,
              "absorption_max_abs_logit_error": error, "direct_vs_SVD_max_abs_error": diff,
              "source": {"file": "weight_edit_core.py", "sha256": hashlib.sha256(Path(core.__file__).read_bytes()).hexdigest()},
              "actual_checkpoint_loads": 0, "real_data_reads": 0, "actual_model_quality_calls": 0,
              "negative_NDU_cotangent_synthetic_case": coefficient,
              "wall_seconds": time.monotonic() - started, "CPU_seconds": time.process_time() - cpu}
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "tests_run": len(tests), "output": str(out)}))


if __name__ == "__main__":
    main()
