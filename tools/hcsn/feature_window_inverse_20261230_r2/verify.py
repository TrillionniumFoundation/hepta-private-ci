"""Bounded, predeclared interval proof checks for a fixed finite observer."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import time
import uuid

import mpmath as mp
import numpy as np
import scipy

import interval_ad as M

HERE, ROOT = M.HERE, M.ROOT
KERNEL = ROOT / "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py"
KERNEL_HASH = "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6"


def fingerprint():
    paths = [M.SOURCE, KERNEL] + [HERE / name for name in ("design.py", "DESIGN.json", "PROTOCOL_ZH.md", "interval_ad.py", "verify.py", "THEOREM_ZH.md")]
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def serial_matrix(matrix):
    return [[str(v) for v in row] for row in matrix]


def radius_record(radius):
    result = M.jacobian_box(radius)
    contraction = M.contraction(result["jacobian"])
    checks = {k: bool(v) for k, v in result["checks"].items()}
    checks["q_strictly_below_half"] = bool(contraction["q"] < mp.iv.mpf(".5"))
    checks["A_infinity_norm_below_70000"] = bool(contraction["A_norm"] < 70000)
    return {
        "radius_z": radius,
        "half_widths_eta": [format(Decimal(v) * Decimal(radius), "f") for v in M.DESIGN["coordinate_scales"]],
        "q_upper_enclosure": str(contraction["q"]),
        "preconditioner_infinity_norm_upper_enclosure": str(contraction["A_norm"]),
        "row_sum_upper_enclosures": [str(v) for v in contraction["row_bounds"]],
        "maximum_cdf_argument_abs_upper_enclosure": str(result["maximum_cdf_argument_abs"]),
        "boundary_enclosure": str(result["model"].b.v),
        "margins": {k: str(v) for k, v in result["margins"].items()},
        "jacobian_enclosure": serial_matrix(result["jacobian"]),
        "I_minus_AJ_enclosure": serial_matrix(contraction["residual"]),
        "checks": checks, "accepted": all(checks.values()),
    }


def center_independent_differentiation():
    actual = M.jacobian_box("0")
    with mp.workdps(90):
        center, scales = [mp.mpf(v) for v in M.DESIGN["center"]], [mp.mpf(v) for v in M.DESIGN["coordinate_scales"]]
        differences, contained = [], []
        for i, observation in enumerate(M.DESIGN["observations"]):
            channel = M.CHANNELS.index(observation["channel"])
            def value(*eta):
                return M.REF.ClosedHX(M.REF.physical_theta(eta)).observe(mp.mpf(observation["asset"]))[channel]
            for j in range(7):
                derivative = mp.diff(value, tuple(center), tuple(int(k == j) for k in range(7))) * scales[j]
                enclosure = actual["jacobian"][i][j]
                midpoint = (mp.mpf(enclosure.a) + mp.mpf(enclosure.b)) / 2
                differences.append(abs(midpoint - derivative))
                contained.append(bool(enclosure.a <= derivative and derivative <= enclosure.b))
        error = max(differences)
        return {
            "scope": "Independent high-precision numerical differentiation is an implementation check, not the uniform proof.",
            "dps": 90, "entries": 49, "numerical_derivatives_contained": all(contained),
            "maximum_midpoint_absolute_difference": mp.nstr(error, 30),
            "passed": bool(error < mp.mpf("1e-55") and all(contained)),
        }


def actual_r11_comparison(radius):
    if hashlib.sha256(KERNEL.read_bytes()).hexdigest() != KERNEL_HASH:
        raise ValueError("Frozen R11 source differs")
    spec = importlib.util.spec_from_file_location("window_inverse_frozen_r11", KERNEL)
    hx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hx)
    zero = ["0"] * 7
    direction = [1, -1, 1, -1, 1, -1, 1]
    shifts = [zero] + [[str(Decimal(radius) * Decimal(sign * d)) for d in direction] for sign in (-1, 1)]
    value_error, gradient_error = 0., 0.
    center = np.asarray(M.DESIGN["center"], dtype=float)
    scales = np.asarray(M.DESIGN["coordinate_scales"], dtype=float)
    assets = sorted({v["asset"] for v in M.DESIGN["observations"]}, key=float)
    for displacement in shifts:
        point = M.jacobian_box("0", displacement)
        eta = center + scales * np.asarray(displacement, dtype=float)
        theta = np.asarray(M.REF.physical_theta(eta), dtype=float)
        cached = {}
        for asset in assets:
            values, full = hx.evaluate(theta, float(asset), coordinate="asset")
            b, equity, F, G, _ = values
            jac = np.vstack(((b * full[1] - equity * full[0]) / (equity + b) ** 2,
                             full[2], full[3]))[:, [0, 1, 2, 3, 4, 5, 8]] * scales
            cached[asset] = (np.array([equity / (equity + b), F, G]), jac)
        for i, item in enumerate(M.DESIGN["observations"]):
            channel = M.CHANNELS.index(item["channel"])
            channel_values, jac = cached[item["asset"]]
            midpoint = float((mp.mpf(point["values"][i].a) + mp.mpf(point["values"][i].b)) / 2)
            value_error = max(value_error, abs(channel_values[channel] - midpoint))
            for j, interval in enumerate(point["jacobian"][i]):
                midpoint = float((mp.mpf(interval.a) + mp.mpf(interval.b)) / 2)
                gradient_error = max(gradient_error, abs(jac[channel, j] - midpoint))
    return {
        "scope": "Finite binary64 evaluation/derivative comparison, not a rigorous total floating-point error bound.",
        "parameter_points": len(shifts), "fixed_physical_assets": assets,
        "maximum_observation_absolute_difference": value_error,
        "maximum_scaled_gradient_absolute_difference": gradient_error,
        "passed": bool(value_error < 2e-9 and gradient_error < 2e-8),
    }


def negative_controls(radius):
    observations = [dict(row) for row in M.DESIGN["observations"]]
    observations[-1] = dict(observations[-2])
    duplicated = M.jacobian_box("0", observations=observations)
    repeated_q = M.contraction(duplicated["jacobian"])["q"]
    box = M.jacobian_box(radius)
    zeroed = [row[:] for row in M.DESIGN["preconditioner"]]
    zeroed[0] = ["0"] * 7
    bad_q = M.contraction(box["jacobian"], zeroed)["q"]
    domain_rejected = False
    try:
        M.monotone_cdf(mp.iv.mpf([-6, 6]))
    except ValueError:
        domain_rejected = True
    return {
        "repeated_observation_q_upper_enclosure": str(repeated_q),
        "repeated_observation_reason": "Two exact output rows coincide, so their derivative rows coincide and a 7D differentiable inverse is impossible.",
        "zero_preconditioner_row_q_upper_enclosure": str(bad_q),
        "zero_preconditioner_row_reason": "The corresponding row of I-AJ is an exact unit vector, so its row sum is exactly 1.",
        "cdf_declared_domain_rejected": domain_rejected,
        "passed": bool(repeated_q >= 1 and bad_q >= 1 and domain_rejected),
    }


def run(source_commit):
    started, started_at = time.perf_counter(), datetime.now(timezone.utc).isoformat()
    before = fingerprint()
    if before[str(M.SOURCE.relative_to(ROOT))] != M.SOURCE_HASH or before[str(KERNEL.relative_to(ROOT))] != KERNEL_HASH:
        raise ValueError("Frozen dependency identity mismatch")
    mp.iv.dps = M.DPS
    rows = []
    for radius in M.RADII:
        if time.perf_counter() - started > 180:
            raise RuntimeError("Declared 180 second pre-step verification budget exceeded")
        try:
            row = radius_record(radius)
        except Exception as error:
            row = {"radius_z": radius, "accepted": False,
                   "failure": {"type": type(error).__name__, "message": str(error)}}
        rows.append(row)
        print(json.dumps({"radius": radius, "accepted": row["accepted"],
                          "q_upper_enclosure": row.get("q_upper_enclosure"),
                          "failure": row.get("failure")}), flush=True)
    selected = next((row for row in rows if row["accepted"]), None)
    independent = center_independent_differentiation()
    r11 = actual_r11_comparison(selected["radius_z"]) if selected else None
    controls = negative_controls(selected["radius_z"]) if selected else None
    checks = {
        "all_nine_declared_radii_recorded": [row["radius_z"] for row in rows] == list(M.RADII),
        "nonempty_box_with_strict_uniform_bound": selected is not None,
        "center_independent_derivatives": independent["passed"],
        "frozen_r11_fixed_asset_comparison": r11 is not None and r11["passed"],
        "necessary_negative_controls": controls is not None and controls["passed"],
        "source_bytes_unchanged": before == fingerprint(),
    }
    return {
        "schema": "hepta.hcsn.finite-window-inverse.verification.v1",
        "execution_id": os.environ.get("HCSN_EXECUTION_ID", str(uuid.uuid4())),
        "started_at_utc": started_at,
        "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "local audit CPU"),
        "source_commit": source_commit, "source_sha256": before,
        "interval_dps": M.DPS, "design": M.DESIGN,
        "radius_attempts": rows,
        "selected_radius_z": None if selected is None else selected["radius_z"],
        "selected_half_widths_eta": None if selected is None else selected["half_widths_eta"],
        "uniform_rational_bounds": None if selected is None else {
            "q_strict_upper": "0.5", "A_infinity_norm_strict_upper": "70000",
            "scaled_coordinate_inverse_lipschitz_strict_upper": "140000",
            "unscaled_seven_coordinate_inverse_lipschitz_strict_upper": "1400000",
            "noise_scope": "Two exact model outputs in the declared box; if both are within epsilon of one dataset, use 2*epsilon.",
        },
        "center_derivative_check": independent, "r11_numerical_comparison": r11,
        "negative_controls": controls,
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "scipy": scipy.__version__, "mpmath": mp.__version__,
                        "openblas_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
                        "omp_threads": os.environ.get("OMP_NUM_THREADS")},
        "runtime_seconds": time.perf_counter() - started,
        "checks": checks, "accepted": all(checks.values()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    arguments = parser.parse_args()
    if len(arguments.source_commit) != 40 or any(c not in "0123456789abcdef" for c in arguments.source_commit):
        raise ValueError("Use a full lowercase source commit SHA")
    result = run(arguments.source_commit)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: result[k] for k in ("execution_id", "accepted", "selected_radius_z", "checks", "runtime_seconds")}))
    raise SystemExit(0 if result["accepted"] else 1)
