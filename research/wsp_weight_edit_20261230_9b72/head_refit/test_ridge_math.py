"""Data-free synthetic qualification; no original checkpoints or data paths."""
import argparse
from fractions import Fraction
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import time
import unittest
from unittest.mock import patch

import torch
import ridge_math as rm

ALL_COUNTS = []
EVIDENCE = {"explicit_deleted_row_solves": 0, "exact_rational_reference_solves": 0, "additional_synthetic_autograd_calls": 0}


def counts():
    value = rm.new_counts(); ALL_COUNTS.append(value); return value


def fixture():
    h = torch.tensor([[-.5, .25], [.25, -.5], [.5, .75], [-.25, -.125], [.125, .5]], dtype=torch.float64)
    target = torch.arange(35, dtype=torch.float64).reshape(5, 7).sub(17).div(32)
    lengths = torch.tensor([1, 2, 4, 5, 5], dtype=torch.int64)
    target[0, 0] = -1
    mask = torch.arange(7)[None, :] < lengths[:, None]
    target[~mask] = 0
    theta0 = torch.arange(21, dtype=torch.float64).reshape(3, 7).sub(10).div(256)
    theta0[0, 6] = -0.0
    return h, target, lengths, theta0


def exact_solve(A, b):
    # Independent tiny exact rational reference, only public synthetic fixtures.
    rows = [list(a) + [v] for a, v in zip(A, b)]
    for j in range(len(rows)):
        pivot = next(i for i in range(j, len(rows)) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        value = rows[j][j]; rows[j] = [x / value for x in rows[j]]
        for i in range(len(rows)):
            if i != j:
                v = rows[i][j]; rows[i] = [x - v * y for x, y in zip(rows[i], rows[j])]
    EVIDENCE["exact_rational_reference_solves"] += 1
    return [row[-1] for row in rows]


class RidgeTests(unittest.TestCase):
    def test_directed_rounding_and_trace_bound(self):
        for value in (Fraction(1, 3), Fraction(1, 7), Fraction(2) ** -100, Fraction(2) ** 900 + 1):
            up, down = rm.directed(value, True), rm.directed(value, False)
            self.assertGreaterEqual(rm.exact(up), value); self.assertLessEqual(rm.exact(down), value)
            self.assertLessEqual(up - down, math.ulp(up))
        data, report = rm.prepare(torch, *fixture(), counts())
        self.assertGreater(Fraction(**{k: int(v) for k, v in report["weight_absolute_quantization_error_max"].items()}), 0)
        for group in data["groups"]:
            for exponent in rm.GAMMA_EXPONENTS:
                gamma = Fraction(2) ** exponent
                lam, eta = rm.bounds(group, gamma)
                self.assertGreaterEqual(rm.exact(lam), gamma * group["tau_f"])
                self.assertLessEqual(rm.exact(eta), Fraction(1, 2) / (group["tau_f"] + rm.exact(lam)))
                self.assertLessEqual(1 + group["tau_f"] / rm.exact(lam), 1 + 1 / gamma)

    def test_direct_solution_against_exact_rational_reference(self):
        data, _ = rm.prepare(torch, *fixture(), counts())
        delta, lambdas, _, _ = rm.solve_one(torch, data, Fraction(1, 16), counts(), False)
        X = [[rm.exact(v) for v in row] for row in data["X"].tolist()]
        maximum = 0.0
        for group in data["groups"]:
            d = [rm.exact(v) for v in group["d"].tolist()]
            start, end = group["start"], group["end"]
            lam = rm.exact(lambdas[start])
            A = [[sum(d[i] * X[i][a] * X[i][b] for i in range(5)) + (lam if a == b else 0)
                  for b in range(3)] for a in range(3)]
            for j in range(start, end):
                rhs = [sum(d[i] * X[i][a] * rm.exact(data["r"][i, j]) for i in range(5)) for a in range(3)]
                reference = exact_solve(A, rhs)
                maximum = max(maximum, *(abs(float(reference[a]) - float(delta[a, j])) for a in range(3)))
        self.assertLess(maximum, 2e-12)
        EVIDENCE["direct_vs_exact_rational_max_abs"] = maximum

    def test_hat_LOO_matches_explicit_deleted_row_refits(self):
        data, _ = rm.prepare(torch, *fixture(), counts())
        _, _, _, report = rm.solve_one(torch, data, Fraction(1, 16), counts(), True)
        squared = torch.zeros(5, dtype=torch.float64)
        for group in data["groups"]:
            start, end = group["start"], group["end"]
            lam, _ = rm.bounds(group, Fraction(1, 16))
            for omitted in group["active"]:
                d = group["d"].clone(); d[omitted] = 0
                A = data["X"].T @ (d[:, None] * data["X"]) + lam * torch.eye(3, dtype=torch.float64)
                rhs = data["X"].T @ (d[:, None] * data["r"][:, start:end])
                deleted = torch.linalg.solve(A, rhs)
                prediction = torch.tanh(data["base"][omitted, start:end] + data["X"][omitted] @ deleted)
                squared[omitted] += (prediction - data["target"][omitted, start:end]).square().sum()
                EVIDENCE["explicit_deleted_row_solves"] += 1
        expected = float((squared / data["lengths"]).mean())
        error = abs(expected - report["LOO_masked_PCM_MSE"])
        self.assertLess(error, 2e-12)
        EVIDENCE["hat_LOO_vs_explicit_deleted_row_score_abs_error"] = error

    def test_gradient_and_fixed_512_step_trajectory(self):
        data, _ = rm.prepare(torch, *fixture(), counts())
        direct, lambdas, steps, _ = rm.solve_one(torch, data, Fraction(1), counts(), False)
        trial = torch.full_like(direct, .125, requires_grad=True)
        loss = rm.objective(torch, data, trial, lambdas)
        gradient, = torch.autograd.grad(loss, trial)
        EVIDENCE["additional_synthetic_autograd_calls"] += 1
        explicit = 2 * (data["X"].T @ ((data["X"] @ trial.detach() - data["r"]) * data["mask"] * data["weights"][:, None])
                        + trial.detach() * lambdas[None, :])
        self.assertLess(float((gradient - explicit).abs().max()), 2e-14)
        counter = counts()
        snapshots, report = rm.matched_gd(torch, data, lambdas, steps, direct, counter)
        self.assertEqual(counter["full_batch_autograd_steps"], 512)
        self.assertEqual(set(snapshots), {128, 512})
        self.assertLess(float((snapshots[512] - direct).abs().max()), 2e-12)
        self.assertLessEqual(report["snapshots"]["512"]["surrogate_J"], report["snapshots"]["128"]["surrogate_J"] + 1e-13)
        EVIDENCE["GD512_vs_direct_well_conditioned_max_abs"] = float((snapshots[512] - direct).abs().max())

    def test_complete_fit_counts_custody_and_unsupported_columns(self):
        tensors = fixture()
        before = [rm.identity(torch, value) for value in tensors]
        counter = counts()
        candidates, report = rm.fit(torch, *tensors, counter)
        self.assertEqual(set(candidates), {"zero", "constant", "direct", "GD128", "GD512", "permuted"})
        self.assertEqual(counter["Cholesky_factorizations"], 7 * 4)
        self.assertEqual(counter["Gram_formations"], 2 * 4)
        self.assertEqual(counter["linear_solve_calls"], 13 * 4)
        self.assertEqual(counter["full_batch_autograd_steps"], 512)
        self.assertEqual(before, [rm.identity(torch, value) for value in tensors])
        self.assertEqual(report["preparation"]["valid_clip_count"], 1)
        for name, tensor in candidates.items():
            if name == "zero":
                self.assertTrue(bool((tensor == 0).all()))
            else:
                self.assertEqual(rm.identity(torch, tensor[:, 5:]), rm.identity(torch, tensors[-1][:, 5:]))
        self.assertTrue(bool((candidates["constant"][:-1, :5] == 0).all()))
        self.assertFalse(report["permuted"]["targets_and_lengths_permuted"])
        EVIDENCE["complete_fixture_fit_counts"] = counter.copy()

    def test_permutation_rebuilds_mask_weighted_trace(self):
        h, target, lengths, theta0 = fixture()
        original, _ = rm.prepare(torch, h, target, lengths, theta0, counts())
        order = rm.permutation(5)
        permuted, _ = rm.prepare(torch, h[order], target, lengths, theta0, counts())
        self.assertEqual(sorted(order), list(range(5)))
        self.assertNotEqual(order, list(range(5)))
        self.assertTrue(any(a["tau_f"] != b["tau_f"] for a, b in zip(original["groups"], permuted["groups"])))
        self.assertTrue(torch.equal(permuted["target"], original["target"]))
        self.assertTrue(torch.equal(permuted["lengths"], original["lengths"]))

    def test_tie_boundary_and_nonfinite_grid_failure(self):
        self.assertEqual(rm.choose_grid([1.0] * 6), 5)
        scores = [2.0, 1.0, 2.0, 2.0, 1.0 + rm.TIE_TOL, 1.0 + 2 * rm.TIE_TOL]
        self.assertEqual(rm.choose_grid(scores), 4)
        with self.assertRaises(ArithmeticError):
            rm.choose_grid([1.0, 1.0, math.nan, 1.0, 1.0, 1.0])

    def test_fail_closed_no_grid_deletion_and_invalid_input(self):
        h, target, lengths, theta0 = fixture()
        h[0, 0] = math.nan
        with self.assertRaises(ArithmeticError):
            rm.prepare(torch, h, target, lengths, theta0, counts())
        data, _ = rm.prepare(torch, *fixture(), counts())
        counter = counts()
        with patch.object(torch.linalg, "cholesky_ex", return_value=(torch.zeros((3, 3)), torch.tensor(1))):
            with self.assertRaises(ArithmeticError):
                rm.grid(torch, data, counter)
        self.assertEqual(counter["Cholesky_factorizations"], 1)
        self.assertEqual(counter["full_batch_autograd_steps"], 0)

    def test_reject_fractional_float_zero_and_out_of_range_lengths(self):
        h, target, lengths, theta0 = fixture()
        fractional = lengths.double(); fractional[0] = 1.5
        zero = lengths.clone(); zero[0] = 0
        beyond = lengths.clone(); beyond[0] = 8
        for invalid in (fractional, lengths.double(), lengths.to(torch.int32), zero, beyond):
            with self.assertRaises(ArithmeticError):
                rm.prepare(torch, h, target, invalid, theta0, counts())


def pin(path):
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    source = pin(here / "ridge_math.py")
    assert source["sha256"] == args.source_sha256
    assert str(torch.__version__) == "2.9.1+cpu" and platform.python_version() == "3.12.3"
    torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
    started, cpu = time.monotonic(), time.process_time()
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RidgeTests))
    totals = {key: sum(c[key] for c in ALL_COUNTS) for key in rm.new_counts()}
    report = {"schema": "hepta.head-refit.synthetic-qualification.v1", "status": "PASS" if result.wasSuccessful() else "FAILED",
        "source": source, "test_source": pin(Path(__file__).resolve()), "tests_run": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors), "log": stream.getvalue(),
        "synthetic_math_counts": totals, "evidence": EVIDENCE,
        "checkpoint_loads": 0, "original_capture_loads": 0, "real_model_calls": 0,
        "validation_test_or_external_inputs_read": False,
        "runtime": {"torch": str(torch.__version__), "python": platform.python_version(),
                    "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads()},
        "wall_seconds": time.monotonic() - started, "CPU_seconds": time.process_time() - cpu,
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}
    assert source == pin(here / "ridge_math.py")
    raw = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    destination = Path(args.output)
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    assert destination.read_bytes() == raw
    print(json.dumps({"status": report["status"], "tests_run": result.testsRun, "result": pin(destination), "log": stream.getvalue()}))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
