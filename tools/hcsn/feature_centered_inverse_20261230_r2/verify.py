"""Frozen bounded verification of the centered Hessian inclusion and error gate."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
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

import centered as C


HERE, ROOT = C.HERE, C.ROOT
KERNEL = ROOT / "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py"
KERNEL_HASH = "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6"
MAX_SECONDS = 360.


def fingerprint():
    paths = list(C.PINS) + [KERNEL] + [HERE / name for name in ("centered.py", "verify.py", "PROTOCOL_ZH.md", "THEOREM_ZH.md")]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def interval_json(value):
    if hasattr(value, "_mpi_"):
        return str(value)
    if isinstance(value, dict):
        return {k: interval_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [interval_json(v) for v in value]
    return value


def check_budget(started):
    if time.perf_counter() - started > MAX_SECONDS:
        raise RuntimeError("Declared 360 second pre-step budget exhausted")


def direction():
    with mp.workdps(90):
        column = [mp.mpf(row[1]) for row in C.DESIGN["preconditioner"]]
        maximum = max(abs(v) for v in column)
        return [mp.nstr(v / maximum, 30) for v in column]


def scale_direction(radius, divisor, values):
    with localcontext() as context:
        context.prec = 100
        return [str(Decimal(radius) * Decimal(v) / Decimal(divisor)) for v in values]


def center_derivatives(center):
    old = C.M.jacobian_box("0")
    gradient_error = 0.
    for i, observation in enumerate(center["observations"]):
        for j in range(7):
            with mp.workdps(90):
                a, b = observation.d[j], old["jacobian"][i][j]
                x = (mp.mpf(a.a) + mp.mpf(a.b)) / 2
                y = (mp.mpf(b.a) + mp.mpf(b.b)) / 2
                gradient_error = max(gradient_error, float(abs(x - y)))
    contained, errors = [], []
    with mp.workdps(90):
        eta = tuple(mp.mpf(v) for v in C.DESIGN["center"])
        scales = [mp.mpf(v) for v in C.DESIGN["coordinate_scales"]]
        for i, item in enumerate(C.DESIGN["observations"]):
            channel = C.M.CHANNELS.index(item["channel"])
            def value(*coordinates):
                return C.REF.ClosedHX(C.REF.physical_theta(coordinates)).observe(mp.mpf(item["asset"]))[channel]
            for p, (j, k) in enumerate(C.PAIRS):
                order = tuple(int(l == j) + int(l == k) for l in range(7))
                numeric = mp.diff(value, eta, order) * scales[j] * scales[k]
                actual = center["observations"][i].h[p]
                contained.append(bool(actual.a <= numeric and numeric <= actual.b))
                midpoint = (mp.mpf(actual.a) + mp.mpf(actual.b)) / 2
                errors.append(abs(numeric - midpoint))
        error = max(errors)
        return {"scope": "Independent numerical derivative checks, not the uniform-box proof.",
                "dps": 90, "symmetric_second_derivative_entries": 196,
                "all_numeric_hessians_contained": all(contained),
                "maximum_hessian_midpoint_error": mp.nstr(error, 30),
                "maximum_old_first_order_midpoint_error": gradient_error,
                "passed": bool(all(contained) and error < mp.mpf("1e-50") and gradient_error < 1e-50)}


def radius_attempt(center, radius, *, centered_nodes=True):
    started = time.perf_counter()
    box = C.evaluate(radius, centered_nodes=centered_nodes)
    bound = C.centered_bound(center, box, radius)
    checks = dict(box["checks"])
    checks["q_below_half"] = bool(bound["q"] < mp.iv.mpf(".5"))
    checks["A_norm_below_70000"] = bool(bound["A_norm"] < 70000)
    row = {"radius_z": radius, "centered_nodes": centered_nodes,
           "refined_node_count": box["refined_nodes"], "q_upper": str(bound["q"]),
           "center_residual_row_upper": [str(v) for v in bound["base_row_bounds"]],
           "hessian_row_absolute_sum_upper": [str(v) for v in bound["hessian_row_absolute_sums"]],
           "row_contraction_upper": [str(v) for v in bound["row_bounds"]],
           "A_norm_upper": str(bound["A_norm"]),
           "boundary_enclosure": str(box["model"].b.v),
           "maximum_cdf_argument_abs_upper": str(box["maximum_cdf_argument_abs"]),
           "margins": {k: str(v) for k, v in box["margins"].items()},
           "checks": checks, "accepted": all(checks.values()),
           "runtime_seconds": time.perf_counter() - started}
    return row, box, bound


def negative_controls(center, selected, bound, radius, fixed_direction):
    displacement = scale_direction(radius, "2", fixed_direction)
    point = C.M.jacobian_box("0", displacement)
    actual = C.M.contraction(point["jacobian"])
    lower = max(sum((abs(v).a for v in row), mp.iv.mpf(0)).a for row in actual["residual"])
    omitted_bound = max(bound["base_row_bounds"])
    zeroed = [row[:] for row in C.DESIGN["preconditioner"]]
    zeroed[0] = ["0"] * 7
    bad = C.centered_bound(center, selected, radius, zeroed)
    return {"offcenter_coordinates": displacement,
            "actual_offcenter_I_minus_AJ_norm_lower": str(lower),
            "incorrect_omitted_Hessian_bound": str(omitted_bound),
            "omitted_variation_is_false": bool(lower > omitted_bound),
            "zeroed_A_row_q_upper": str(bad["q"]),
            "zeroed_A_row_rejected": bool(bad["q"] >= 1),
            "passed": bool(lower > omitted_bound and bad["q"] >= 1)}


def numerical_gate(radius, fixed_direction):
    if hashlib.sha256(KERNEL.read_bytes()).hexdigest() != KERNEL_HASH:
        raise ValueError("Frozen kernel differs")
    spec = importlib.util.spec_from_file_location("centered_inverse_frozen_r11", KERNEL)
    hx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hx)
    z1, z2 = ["0"] * 7, scale_direction(radius, "100", fixed_direction)

    def numeric(z):
        with mp.workdps(90):
            eta = [mp.mpf(c) + mp.mpf(s) * mp.mpf(v)
                   for c, s, v in zip(C.DESIGN["center"], C.DESIGN["coordinate_scales"], z)]
            theta = np.asarray(C.REF.physical_theta(eta), dtype=float)
        cached, values = {}, []
        for item in C.DESIGN["observations"]:
            if item["asset"] not in cached:
                output, _ = hx.evaluate(theta, float(item["asset"]), coordinate="asset")
                b, equity, F, G, _ = output
                cached[item["asset"]] = [equity / (equity + b), F, G]
            values.append(float(cached[item["asset"]][C.M.CHANNELS.index(item["channel"])]))
        return values

    y1, y2 = numeric(z1), numeric(z2)
    with localcontext() as context:
        context.prec = 100
        positive = str(Decimal(radius) / 8)
        negative = str(Decimal(radius) / 1000)
    permitted = C.numerical_distance_gate(z1, z2, y1, y2, radius, positive)
    refused = C.numerical_distance_gate(z1, z2, y1, y2, radius, negative)
    return {"scope": "Strict pointwise reference-error bounds for these returned R11 seven observations, including decimal-to-binary input conversion. No uniform R11/HIA error claim.",
            "direction_from_frozen_A_column_1": fixed_direction, "z1": z1, "z2": z2,
            "actual_binary64_observations": [y1, y2],
            "positive_gate": interval_json(permitted), "negative_gate": interval_json(refused),
            "passed": permitted["passed"] and not refused["passed"]}


def run(source_commit):
    started, when = time.perf_counter(), datetime.now(timezone.utc).isoformat()
    before = fingerprint()
    center = C.evaluate("0")
    rows, selected, selected_box, selected_bound = [], None, None, None
    for radius in C.RADII:
        check_budget(started)
        try:
            row, box, bound = radius_attempt(center, radius)
            if row["accepted"] and selected is None:
                selected, selected_box, selected_bound = row, box, bound
        except Exception as error:
            row = {"radius_z": radius, "accepted": False,
                   "failure": {"type": type(error).__name__, "message": str(error)}}
        rows.append(row)
        print(json.dumps({"radius": radius, "accepted": row["accepted"],
                          "q_upper": row.get("q_upper"), "failure": row.get("failure")}), flush=True)
    check_budget(started)
    derivatives = center_derivatives(center)
    check_budget(started)
    try:
        no_node, _, _ = radius_attempt(center, "1e-5", centered_nodes=False)
    except Exception as error:
        no_node = {"radius_z": "1e-5", "centered_nodes": False, "accepted": False,
                   "failure": {"type": type(error).__name__, "message": str(error)}}
    fixed_direction = direction()
    check_budget(started)
    controls = negative_controls(center, selected_box, selected_bound, selected["radius_z"], fixed_direction) if selected else None
    check_budget(started)
    gate = numerical_gate(selected["radius_z"], fixed_direction) if selected else None
    checks = {
        "all_nine_predeclared_radii_recorded": [row["radius_z"] for row in rows] == list(C.RADII),
        "strictly_expanded_uniform_stable_box": selected is not None and Decimal(selected["radius_z"]) > Decimal("1e-10"),
        "independent_center_first_second_derivatives": derivatives["passed"],
        "necessary_negative_controls": controls is not None and controls["passed"],
        "pointwise_forward_error_edit_gate": gate is not None and gate["passed"],
        "source_bytes_unchanged": before == fingerprint(),
    }
    half_widths = None if selected is None else [str(Decimal(s) * Decimal(selected["radius_z"])) for s in C.DESIGN["coordinate_scales"]]
    return {"schema": "hepta.hcsn.centered-finite-inverse.v1",
            "execution_id": os.environ.get("HCSN_EXECUTION_ID", str(uuid.uuid4())),
            "started_at_utc": when, "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "local audit CPU"),
            "source_commit": source_commit, "source_sha256": before,
            "fixed_design_sha256": C.PINS[C.OLD / "DESIGN.json"],
            "radius_attempts": rows, "selected_radius_z": None if selected is None else selected["radius_z"],
            "selected_half_widths_eta": half_widths,
            "selected_AH_symmetric_enclosures": None if selected is None else interval_json(selected_bound["preconditioned_hessian"]),
            "symmetric_entry_order": C.PAIRS, "selected_centered_checks": None if selected is None else selected["checks"],
            "old_direct_interval_radius_z": "1e-10",
            "radius_enlargement_factor": None if selected is None else str(Decimal(selected["radius_z"]) / Decimal("1e-10")),
            "rational_uniform_bounds": {"q_strict_upper": ".5", "A_norm_strict_upper": "70000",
                                         "scaled_inverse_lipschitz_upper": "140000"},
            "independent_derivatives": derivatives, "without_node_centering_control": no_node,
            "negative_controls": controls, "pointwise_error_edit_gate": gate,
            "budget": {"pre_step_seconds": MAX_SECONDS, "external_timeout_seconds": 480,
                       "scope": "Pre-step budget does not interrupt an in-flight interval or derivative call."},
            "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                            "mpmath": mp.__version__, "openblas_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
                            "omp_threads": os.environ.get("OMP_NUM_THREADS")},
            "runtime_seconds": time.perf_counter() - started,
            "checks": checks, "accepted": all(checks.values())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if len(args.source_commit) != 40 or any(v not in "0123456789abcdef" for v in args.source_commit):
        raise ValueError("Full lowercase source commit required")
    result = run(args.source_commit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: result[k] for k in ("execution_id", "selected_radius_z", "radius_enlargement_factor", "checks", "accepted", "runtime_seconds")}))
    raise SystemExit(0 if result["accepted"] else 1)
