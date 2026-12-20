"""Preserved structural checks for the invariant-center theoretical extension.

Uses three already-declared physical cases and exact constant-drive solutions.
Does not import or execute the frozen population solver, train, or qualify it.
mpmath comparisons are numerical checks, not outward-roundoff certificates.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
import time

import mpmath as mp


PROTOCOL_SHA256 = "3b4d1673d5ca1181d5ebd6cce7b8df90b5e5cb7555911da6406489b7897920f2"
DIGITS = 90
BISECTION_STEPS = 260
TOLERANCE = "1e-65"
TIMES = ("0", "0.2", "1", "10", "100")
DRIVES = ("-20", "-2", "0", "2", "20")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def number(value):
    return mp.nstr(value, 82)


def geometry(physics):
    p = {key: mp.mpf(value) for key, value in physics.items()}
    p["lambda"] = (p["drift"] + mp.sqrt(p["drift"] ** 2 +
                    2 * p["diffusion"] ** 2 * p["discount"])) / p["diffusion"] ** 2
    p["q"] = mp.exp(-p["discount"] * p["refractory"])
    p["epsilon"] = -mp.expm1(-p["discount"] * p["refractory"])
    return p


def inverse_boundary(p, boundary):
    decay, rho, epsilon = p["lambda"], p["discount"], p["epsilon"]
    y = decay * max(mp.mpf(0), p["reset_level"] - boundary)
    return (boundary + p["drift"] / rho + 1 / decay +
            rho * p["event_cost"] / (p["reward_slope"] * epsilon) -
            p["q"] * (mp.expm1(-y) + y) / (decay * epsilon))


def signed_boundary(p, center, counts):
    decay, epsilon = p["lambda"], p["epsilon"]
    rhs = (epsilon * (1 + decay * (p["reset_level"] - center +
            p["drift"] / p["discount"])) +
            decay * p["discount"] * p["event_cost"] / p["reward_slope"])
    if rhs <= 0:
        raise ValueError("These structural cases must remain on the positive-gap branch")
    lower, upper = mp.mpf(0), rhs / epsilon
    for _ in range(BISECTION_STEPS):
        mid = (lower + upper) / 2
        lhs = epsilon * mid + p["q"] * (mp.expm1(-mid) + mid)
        if lhs < rhs:
            lower = mid
        else:
            upper = mid
    counts["mp_scalar_bisections"] += 1
    counts["mp_bisection_steps"] += BISECTION_STEPS
    return p["reset_level"] - (lower + upper) / (2 * decay)


def sigmoid(value):
    return 1 / (1 + mp.exp(-value))


def verify_cell(label, physics, initial_boundary, initial_position, speed, counts):
    p = geometry(physics)
    H, b0, L = p["reset_level"], mp.mpf(initial_boundary), mp.mpf(speed)
    delta = (H - b0) / 2
    lower_boundary, upper_boundary = b0 - mp.mpf(2) / 5, H - delta
    lower = inverse_boundary(p, lower_boundary)
    upper = inverse_boundary(p, upper_boundary)
    initial = inverse_boundary(p, b0)
    width = upper - lower
    z0 = mp.log((initial - lower) / (upper - initial))
    nu, tolerance = 4 * L / width, mp.mpf(TOLERANCE)
    if not (delta > 0 and width > 0 and lower < initial < upper and mp.mpf(initial_position) > b0):
        raise ValueError("The declared known-input window is inadmissible")
    endpoint_errors = [abs(signed_boundary(p, c, counts) - b)
                       for c, b in ((lower, lower_boundary), (initial, b0), (upper, upper_boundary))]
    records = []
    for drive_string in DRIVES:
        drive = mp.mpf(drive_string)
        for time_string in TIMES:
            t = mp.mpf(time_string)

            def path(when, limit=L, start=z0, forcing=drive):
                return lower + width * sigmoid(start + 4 * limit / width * mp.tanh(forcing) * when)

            z = z0 + nu * mp.tanh(drive) * t
            center = path(t)
            boundary = signed_boundary(p, center, counts)
            logistic_derivative = sigmoid(z) * (1 - sigmoid(z))
            factor = 4 * (center - lower) * (upper - center) / width ** 2
            center_velocity = mp.diff(path, t)
            equation_error = abs(center_velocity - L * factor * mp.tanh(drive))
            inverse_error = abs(inverse_boundary(p, boundary) - center)
            slope_inverse = 1 / mp.diff(lambda b: inverse_boundary(p, b), boundary)
            slope_formula = p["epsilon"] / (1 - p["q"] *
                    mp.exp(-p["lambda"] * (H - boundary)))
            actual_channel_slope = slope_inverse * width * logistic_derivative
            slope_lower = p["epsilon"] * width / (2 + 2 * mp.cosh(abs(z0) + nu * t))
            lower_distance = width / (1 + mp.exp(-z0 + nu * t))
            upper_distance = width / (1 + mp.exp(z0 + nu * t))
            derivatives = {
                "L": (mp.diff(lambda value: path(t, limit=value), L),
                      4 * t * logistic_derivative * mp.tanh(drive)),
                "z0": (mp.diff(lambda value: path(t, start=value), z0),
                       width * logistic_derivative),
                "drive": (mp.diff(lambda value: path(t, forcing=value), drive),
                          4 * L * t * logistic_derivative / mp.cosh(drive) ** 2),
            }
            checks = {
                "strict_center_window": bool(lower < center < upper),
                "positive_gap": bool(H - boundary >= delta - tolerance),
                "finite_time_gap_lower_bound": bool(H - boundary >= delta + p["epsilon"] * upper_distance - tolerance),
                "endpoint_distance_bounds": bool(center - lower >= lower_distance - tolerance and
                                                   upper - center >= upper_distance - tolerance),
                "speed_bound": bool(abs(center_velocity) <= L + tolerance),
                "new_ode_identity": bool(equation_error <= tolerance),
                "independent_signed_root_matches_inverse": bool(inverse_error <= tolerance),
                "boundary_slope_identity": bool(abs(slope_inverse - slope_formula) <= tolerance),
                "conditioning_bounds": bool(slope_lower - tolerance <= actual_channel_slope <= width / 4 + tolerance),
                "constant_drive_parameter_derivatives": bool(all(abs(a - b) <= tolerance for a, b in derivatives.values())),
            }
            records.append({"cell": label, "time": time_string, "constant_drive": drive_string,
                "z": number(z), "center": number(center), "boundary": number(boundary),
                "reset_gap": number(H - boundary), "reset_gap_minus_delta": number(H - boundary - delta),
                "new_ode_residual": number(equation_error), "inverse_residual": number(inverse_error),
                "center_velocity": number(center_velocity), "boundary_to_latent_derivative": number(actual_channel_slope),
                "conditioning_lower_bound": number(slope_lower),
                "parameter_derivatives": {name: {"mp_diff": number(a), "formula": number(b),
                                              "absolute_error": number(abs(a - b))}
                                          for name, (a, b) in derivatives.items()},
                "checks": checks, "passed": all(checks.values())})
    step = 2 * width / L
    midpoint = (lower + upper) / 2
    euler = midpoint + step * L * mp.tanh(1)
    latent = lower + width * sigmoid(nu * step * mp.tanh(1))
    counterexample = {"cell": label, "drive": "1", "step": number(step),
        "euler_center": number(euler), "upper_center": number(upper),
        "euler_overshoot": number(euler - upper), "latent_exact_center": number(latent),
        "passed": bool(euler > upper and lower < latent < upper)}
    window = {"cell": label, "physics_binary64": physics, "initial_boundary_binary64": initial_boundary,
        "initial_position_binary64": initial_position, "speed_limit_binary64": speed,
        "reset_gap_floor": number(delta), "boundary_lower": number(lower_boundary),
        "boundary_upper": number(upper_boundary), "center_lower": number(lower),
        "center_upper": number(upper), "center_initial": number(initial),
        "width": number(width), "latent_initial": number(z0), "latent_speed_limit": number(nu),
        "endpoint_root_errors": [number(e) for e in endpoint_errors],
        "passed": all(e <= tolerance for e in endpoint_errors)}
    return window, records, counterexample


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    args = parser.parse_args()
    started = time.perf_counter()
    mp.mp.dps = DIGITS
    directory = Path(__file__).resolve().parent
    root = directory.parent.parent
    protocol_path = root / "qvi_meanfield_v1/QUALIFICATION_PROTOCOL.json"
    if digest(protocol_path) != PROTOCOL_SHA256:
        raise RuntimeError("The previously declared source protocol changed")
    frozen_paths = [root / "qvi_meanfield_v1" / name for name in
                    ("meanfield.py", "run_qualification.py", "QUALIFICATION_PROTOCOL.json")]
    frozen_before = {str(path.relative_to(root)): digest(path) for path in frozen_paths}
    target = Path(args.output)
    target.mkdir(parents=True, exist_ok=False)
    snapshots = target / "sources"
    snapshots.mkdir()
    for path in (Path(__file__), protocol_path):
        shutil.copy2(path, snapshots / path.name)
    freeze = {"utc_start": datetime.now(timezone.utc).isoformat(), "source_sha256": digest(Path(__file__)),
        "protocol_sha256": PROTOCOL_SHA256, "frozen_numerical_sources": frozen_before,
        "mpmath_digits": DIGITS, "mpmath_version": mp.__version__, "scalar_bisection_steps": BISECTION_STEPS,
        "absolute_numerical_check_tolerance": TOLERANCE, "times": TIMES, "constant_drives": DRIVES,
        "window_rule": "delta=(H-b0)/2; lower_boundary=b0-2/5; endpoints use exact-real inverse formula",
        "scope": "Structural constant-drive checks only; no population simulation, task learning, qualification or roundoff proof",
        "environment": {"python": sys.version, "platform": platform.platform()}}
    write(target / "SOURCE_INPUT_FREEZE.json", freeze)
    protocol = json.loads(protocol_path.read_text())
    windows, records, counterexamples, failures = [], [], [], []
    counts = {"mp_scalar_bisections": 0, "mp_bisection_steps": 0,
              "population_solver_calls": 0, "optimization_steps": 0, "training_examples": 0}
    for case in protocol["cases"]:
        for index, physical in enumerate(case["physics"]):
            label = case["name"] + "/" + str(index)
            try:
                window, rows, control = verify_cell(label, physical, case["initial_boundaries"][index],
                    case["initial_positions"][index], case["speed_limits"][index], counts)
                windows.append(window)
                records.extend(rows)
                counterexamples.append(control)
            except Exception as error:
                failures.append({"cell": label, "exception": type(error).__name__, "message": str(error)})
    write(target / "RAW.json", {"windows": windows, "constant_drive_records": records,
                                "euler_counterexamples": counterexamples, "failures": failures})
    summary = {"windows": len(windows), "windows_passed": sum(x["passed"] for x in windows),
        "constant_drive_records": len(records), "constant_drive_records_passed": sum(x["passed"] for x in records),
        "record_checks": sum(len(x["checks"]) for x in records),
        "record_checks_passed": sum(sum(x["checks"].values()) for x in records),
        "euler_counterexamples": len(counterexamples), "euler_counterexamples_verified": sum(x["passed"] for x in counterexamples),
        "maximum_ode_residual": number(max((mp.mpf(x["new_ode_residual"]) for x in records), default=mp.inf)),
        "maximum_inverse_residual": number(max((mp.mpf(x["inverse_residual"]) for x in records), default=mp.inf)),
        "maximum_parameter_derivative_error": number(max((mp.mpf(v["absolute_error"]) for x in records
            for v in x["parameter_derivatives"].values()), default=mp.inf)),
        "minimum_observed_gap_minus_delta": number(min((mp.mpf(x["reset_gap_minus_delta"]) for x in records), default=-mp.inf)),
        "counts": counts, "failures": failures,
        "frozen_numerical_sources_unchanged": all(digest(path) == frozen_before[str(path.relative_to(root))] for path in frozen_paths),
        "verification_source_unchanged": digest(Path(__file__)) == freeze["source_sha256"],
        "wall_seconds_after_imports": time.perf_counter() - started,
        "scope": freeze["scope"]}
    summary["passed"] = bool(not failures and len(windows) == 3 and len(records) == 75 and
        all(x["passed"] for x in windows + records + counterexamples) and
        summary["frozen_numerical_sources_unchanged"] and summary["verification_source_unchanged"])
    write(target / "SUMMARY.json", summary)
    write(target / "FILES.json", {str(path.relative_to(target)): {"sha256": digest(path), "bytes": path.stat().st_size}
                                  for path in sorted(target.rglob("*")) if path.is_file()})
    print(json.dumps(summary, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
