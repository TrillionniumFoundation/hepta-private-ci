"""Qualify the separate dual-contact profile, including both sides of zero."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import time

import mpmath as mp
from reference import integral_oracles, oracle

BASE = [.08, .02, .27, 6.39, 61.68, .23, .035, 1.]
LOW = [.0795, .0198, .268, 6.36, 61.5, .228, .0345, .995]
HIGH = [.0805, .0202, .272, 6.42, 61.86, .232, .0355, 1.005]


def native(binary, rows):
    results = []
    for offset in range(0, len(rows), 128):
        payload = "".join(" ".join(format(v, ".17g") for v in row)+"\n" for row in rows[offset:offset+128])
        call = subprocess.run([str(binary)], input=payload, text=True, capture_output=True, check=True, timeout=30)
        results.extend(json.loads(line) for line in call.stdout.splitlines())
    if len(results) != len(rows):
        raise AssertionError("native row count mismatch")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new receipt")
    started = time.perf_counter()
    mp.mp.dps = 65
    corners = [list(v) for v in itertools.product(*zip(LOW, HIGH))]
    rows = [BASE+[x] for x in [-.1, -.01, -1e-8, 0., 1e-12, 1e-8, 1e-6, .001, .01, .1, .3]]
    rows += [p+[x] for p in corners for x in [-.1, 0., 1e-8, .3]]
    observed = native(args.binary, rows)
    maximum = [0.]*4
    relative_equity = 0.
    for row, actual in zip(rows, observed):
        expected = oracle([mp.mpf(v) for v in row])
        if len(actual["values"]) != 4 or len(actual["jacobian"]) != 4:
            raise AssertionError("native shape mismatch")
        for index, (value, truth) in enumerate(zip(actual["values"], expected)):
            error = float(abs(mp.mpf(value)-truth))
            maximum[index] = max(maximum[index], error)
            if not mp.isfinite(value) or error > (2e-10 if index == 0 else 2e-11):
                raise AssertionError(f"value mismatch: {row}, output={index}, error={error}")
        if 0 < row[-1] <= .001:
            error = float(abs(mp.mpf(actual["values"][2])/expected[2]-1))
            relative_equity = max(relative_equity, error)
            if error > 2e-10:
                raise AssertionError(f"near-zero relative equity error {error}")
        if actual["values"][2] < 0 or not 0 < actual["values"][3] < 1:
            raise AssertionError("channel range violation")

    gradient_rows = [BASE+[x] for x in [-.1, -1e-8, 0., 1e-8, .001, .1, .3]]
    gradient_rows += [corners[i]+[.05] for i in range(0, 256, 17)]
    gradient_observed = native(args.binary, gradient_rows)
    step, max_gradient = mp.mpf("1e-25"), 0.
    for row, actual in zip(gradient_rows, gradient_observed):
        for coordinate in range(9):
            shifted = [mp.mpf(v) for v in row]
            shifted[coordinate] += mp.j*step
            expected = [mp.im(v)/step for v in oracle(shifted)]
            for output, truth in enumerate(expected):
                value = actual["jacobian"][output][coordinate]
                error = float(abs(value-truth)/(1+abs(truth)))
                max_gradient = max(max_gradient, error)
                if not mp.isfinite(value) or error > 2e-9:
                    raise AssertionError(f"Jacobian mismatch at x={row[-1]}, output={output}, coordinate={coordinate}: {error}")

    integral_errors = []
    for x in [.001, .01, .1, .3]:
        point = [mp.mpf(v) for v in BASE+[x]]
        errors = [float(abs(left-right)) for left, right in zip(oracle(point)[2:], integral_oracles(point))]
        integral_errors.append(errors)
        if max(errors) > 1e-40:
            raise AssertionError(f"independent Green/maturity identities failed: {errors}")
    boundary = native(args.binary, [BASE+[0.]])[0]
    if boundary["values"][2] != 0 or any(boundary["jacobian"][2]):
        raise AssertionError("equity contact failed at zero")
    join_errors = []
    for epsilon in [1e-5, 1e-6, 1e-7]:
        sides = native(args.binary, [BASE+[-epsilon], BASE+[epsilon]])
        error = max(abs(v-reference)/(1+abs(reference)) for side in sides
                    for gradient, original in zip(side["jacobian"], boundary["jacobian"])
                    for v, reference in zip(gradient, original))
        join_errors.append(error)
    if join_errors[-1] > 1e-5 or any(new > .2*old for old, new in zip(join_errors, join_errors[1:])):
        raise AssertionError(f"two-sided derivative convergence failed: {join_errors}")
    for rejected in [BASE+[-.100001], BASE+[.300001], BASE[:6]+[.01, 1., 0.]]:
        call = subprocess.run([str(args.binary)], input=" ".join(map(str,rejected))+"\n", text=True, capture_output=True)
        if call.returncode == 0 or call.stdout:
            raise AssertionError("invalid local profile was not rejected atomically")
    paths = [Path(__file__).parent/name for name in ["main.rs", "kernel.rs", "quadrature.rs", "reference.py", "verify.py"]]
    paths.append(Path(__file__).parent.parent/"native_value_channels_r22_20261102"/"dual.rs")
    report = {"status": "pass", "value_rows": len(rows), "physical_box_corners": len(corners),
              "jacobian_rows": len(gradient_rows), "jacobian_entries": len(gradient_rows)*36,
              "max_abs_errors_B_alpha_A_R": maximum, "max_near_equity_relative_error": relative_equity,
              "max_scaled_jacobian_error": max_gradient, "independent_integral_errors_A_R": integral_errors,
              "two_sided_gradient_errors_at_1e5_1e6_1e7": join_errors,
              "baseline_boundary_alpha_A_R": boundary["values"],
              "boundary_risk_state_slope": boundary["jacobian"][3][8],
              "domain": {"lower": LOW, "upper": HIGH, "log_margin": [-.1, .3]},
              "method": "native 16-point Green quadrature; 65-digit closed resolvent and independent Green/maturity integrals",
              "limits": "sampled local box, not uniform error proof; C1 not generally C2; no oscillator, speed, GPU or HIA claim",
              "binary_sha256": hashlib.sha256(args.binary.read_bytes()).hexdigest(),
              "sources": {str(path.relative_to(Path(__file__).parent.parent)):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
              "wall_seconds": time.perf_counter()-started}
    text = json.dumps(report, indent=2, allow_nan=False)+"\n"
    args.output.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
