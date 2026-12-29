"""Portable boundary/gradient comparison against the repository's frozen R11."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import time
import numpy as np
import scipy
from oracle import Parameters, boundary, first_passage


def load_kernel(path):
    spec = importlib.util.spec_from_file_location("r11_kernel", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def internal_boundary(kernel, theta):
    # An internal numerical probe, not an extension of evaluate()'s contract.
    basis = np.eye(9)
    model = kernel.FullHX([kernel.Dual(v, basis[i]) for i, v in enumerate(theta)])
    return float(model.b.v), model.b.g


def finite_difference(theta, coordinate, step):
    def value(offset):
        row = theta.copy()
        row[coordinate] += offset * step
        return boundary(Parameters(*row))["boundary"]
    if coordinate == 5 and theta[coordinate] < 2 * step:
        return (-25 * value(0) + 48 * value(1) - 36 * value(2)
                + 16 * value(3) - 3 * value(4)) / (12 * step)
    return (value(-2) - 8 * value(-1) + 8 * value(1) - value(2)) / (12 * step)


def run(kernel_path, samples, seed):
    started = time.perf_counter()
    kernel = load_kernel(kernel_path)
    rng = np.random.default_rng(seed)
    rows = [kernel.BASE.copy()]
    for _ in range(samples):
        row = kernel.LOWER + rng.random(9) * (kernel.UPPER - kernel.LOWER)
        for coordinate in (2, 5, 6):
            row[coordinate] = math.exp(math.log(kernel.LOWER[coordinate])
                + rng.random() * math.log(kernel.UPPER[coordinate] / kernel.LOWER[coordinate]))
        rows.append(row)
    accepted, rejections, max_error, worst = 0, [], 0., None
    for index, row in enumerate(rows):
        outputs = []
        for call in (lambda: boundary(Parameters(*row))["boundary"],
                     lambda: internal_boundary(kernel, row)[0]):
            try:
                outputs.append({"value": call()})
            except ValueError as exc:
                outputs.append({"error": str(exc)})
        if any("error" in item for item in outputs):
            if not all("error" in item for item in outputs):
                raise AssertionError(f"admissibility disagreement at {index}: {outputs}")
            rejections.append({"index": index, "parameters": row.tolist(), "results": outputs})
            continue
        expected, observed = [item["value"] for item in outputs]
        error = abs(expected - observed) / max(1., abs(expected))
        accepted += 1
        if error >= max_error:
            max_error, worst = error, {"index": index, "parameters": row.tolist(),
                                      "reference": expected, "existing": observed}
    limit_cases = []
    max_gradient_error, max_step_disagreement = 0., 0.
    for liquidity in (0., 1e-16, 1e-12, 1e-8, 1e-4, .01):
        row = kernel.BASE.copy()
        row[5] = liquidity
        reference = boundary(Parameters(*row))
        observed, gradient = internal_boundary(kernel, row)
        errors, steps = [], []
        for coordinate in range(9):
            step = 2e-4 * max(abs(row[coordinate]), .01)
            d1 = finite_difference(row, coordinate, step)
            d2 = finite_difference(row, coordinate, step / 2)
            errors.append(abs(gradient[coordinate] - d2) / max(1., abs(d2)))
            steps.append(abs(d1 - d2) / max(1., abs(d2)))
        max_gradient_error = max(max_gradient_error, *errors)
        max_step_disagreement = max(max_step_disagreement, *steps)
        try:
            kernel.evaluate(row, .1, coordinate="log_distance")
            public_status = "accepted"
        except ValueError:
            public_status = "outside_declared_domain"
        limit_cases.append({"liquidity": liquidity, "reference": reference,
                            "internal_boundary": observed, "public_status": public_status,
                            "max_scaled_gradient_error": max(errors)})
    p = Parameters(*kernel.BASE)
    risks = [first_passage(p, x) for x in (0., 1e-7, .01, .1, 1., 4.)]
    monotone = all(0 <= b <= a <= 1 + 1e-12 for a, b in risks)
    monotone &= all(risks[i + 1][j] <= risks[i][j] for i in range(len(risks)-1) for j in (0, 1))
    checks = {"boundary_values": max_error < 2e-10,
              "limit_gradients": max_gradient_error < 2e-6,
              "finite_difference_step_agreement": max_step_disagreement < 2e-6,
              "risk_order_and_monotonicity": monotone,
              "zero_liquidity_public_domain_unchanged": limit_cases[0]["public_status"] == "outside_declared_domain"}
    checks = {name: bool(value) for name, value in checks.items()}
    return {"schema": "hcsn.rollover_resolvent_oracle.v1", "seed": seed,
            "source_kernel_sha256": hashlib.sha256(kernel_path.read_bytes()).hexdigest(),
            "source_sha256": {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                              for name in ("oracle.py", "qualify.py")},
            "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                        "scipy": scipy.__version__, "platform": platform.platform()},
            "sampled_profiles": len(rows), "accepted_profiles": accepted,
            "rejected_profiles": rejections, "max_scaled_boundary_error": max_error,
            "worst_boundary_case": worst, "limit_cases": limit_cases,
            "max_scaled_gradient_error": max_gradient_error,
            "max_scaled_step_disagreement": max_step_disagreement,
            "checks": checks, "passed": all(checks.values()),
            "elapsed_seconds": time.perf_counter() - started,
            "scope": "Sampled numerical qualification only; original frozen runtime remains unchanged."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kernel", type=Path, default=Path(__file__).resolve().parent.parent
                        / "calibrated_operator_r11_20261031/numerics/kernel.py")
    parser.add_argument("--samples", type=int, default=400)
    parser.add_argument("--seed", type=int, default=28122026)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    result = run(args.kernel, args.samples, args.seed)
    payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(payload)
    print(payload)
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
