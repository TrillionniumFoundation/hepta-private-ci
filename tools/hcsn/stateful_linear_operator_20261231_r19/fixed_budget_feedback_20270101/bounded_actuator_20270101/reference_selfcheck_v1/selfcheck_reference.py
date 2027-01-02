"""Small independent audit of the frozen constant-control reference only."""
import hashlib
import json
import platform
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import mpmath
from mpmath import mp
import independent_reference as reference


ROOT = Path(__file__).resolve().parent
PROTOCOL = json.loads((ROOT / "PROTOCOL.json").read_text())
CTX = mp.clone()
CTX.dps = PROTOCOL["quadrature_dps"]


def identity(path):
    content = path.read_bytes()
    return {"name": path.name, "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "git_blob": hashlib.sha1(
                b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()}


def decimal(value):
    return CTX.nstr(value, 100)


def evaluate(case):
    keys = ("beta", "diffusion", "horizon", "start", "control",
            "temperature", "hit_cost", "dual")
    arguments = [case[key] for key in keys]
    actual = reference.constant_reference(*arguments, dps=PROTOCOL["reference_dps"])
    b, diffusion, horizon, start, control, lam, cost, dual = map(CTX.mpf, arguments)
    drift = b - control
    sigma = CTX.sqrt(2 * diffusion * horizon)
    density_calls = 0

    def first_density(t):
        if not t:
            return CTX.mpf(0)
        return (start / CTX.sqrt(4 * CTX.pi * diffusion * t**3)
                * CTX.exp(-(start - drift * t)**2 / (4 * diffusion * t)))

    def killed_images(y):
        normalizer = CTX.sqrt(4 * CTX.pi * diffusion * horizon)
        first = CTX.exp(-(y - start + drift * horizon)**2
                        / (4 * diffusion * horizon))
        image = CTX.exp(drift * start / diffusion
                       - (y + start + drift * horizon)**2
                       / (4 * diffusion * horizon))
        return (first - image) / normalizer

    segments = [0, horizon / 4, horizon / 2, horizon]
    probability, probability_error = CTX.quad(first_density, segments, error=True)
    moment, moment_error = CTX.quad(lambda t: t * first_density(t),
                                   segments, error=True)
    remaining, remaining_error = CTX.quad(
        lambda t: (horizon-t) * first_density(t), segments, error=True)
    lifetime = horizon - remaining
    mass, mass_error = CTX.quad(
        killed_images, [0, start, start + 4*sigma, CTX.inf], error=True)
    independent = {"probability": probability, "hit_time_moment": moment,
                   "active_time": lifetime}
    independent["energy"] = lam * control**2 * lifetime / (4 * diffusion)
    independent["original_value"] = cost*probability + independent["energy"]
    independent["penalized_value"] = (
        (cost+dual)*probability + independent["energy"])
    tolerance = CTX.mpf(PROTOCOL["absolute_tolerance"])
    comparisons = []

    def compare(name, observed, expected):
        error = abs(observed-expected)
        comparisons.append({"name": name, "observed": decimal(observed),
                            "independent": decimal(expected),
                            "absolute_error": decimal(error),
                            "passed": bool(error <= tolerance)})

    for key in ("probability", "hit_time_moment", "active_time"):
        compare(key, CTX.mpf(actual["decimal_strings"][key]), independent[key])
    compare("killed_mass_plus_probability",
            mass + CTX.mpf(actual["decimal_strings"]["probability"]), CTX.mpf(1))
    for key in ("energy", "original_value", "penalized_value"):
        compare(key, CTX.mpf(actual["decimal_strings"][key]), independent[key])
    for name, target in (("x_over_4", start/4), ("x", start),
                         ("x_plus_sigma", start+sigma),
                         ("x_plus_4sigma", start+4*sigma)):
        observed = reference.killed_density(
            case["beta"], case["diffusion"], case["horizon"], case["start"],
            case["control"], decimal(target), dps=PROTOCOL["reference_dps"])
        density_calls += 1
        compare("killed_density_y_"+name,
                CTX.mpf(observed["decimal_strings"]["density"]),
                killed_images(target))
    return {"id": case["id"], "inputs": case,
            "effective_toward_drift": decimal(drift),
            "reference": actual, "comparisons": comparisons,
            "quadrature_values": {
                "first_hit_mass": decimal(probability),
                "truncated_first_moment": decimal(moment),
                "remaining_time_integral": decimal(remaining),
                "killed_mass": decimal(mass)},
            "heuristic_quadrature_error_estimates": {
                "first_hit_mass": decimal(probability_error),
                "truncated_first_moment": decimal(moment_error),
                "remaining_time_integral": decimal(remaining_error),
                "killed_mass": decimal(mass_error)},
            "actual_quadratures": 4, "actual_density_spots": density_calls,
            "passed": all(row["passed"] for row in comparisons)}


def main():
    started = datetime.now(timezone.utc).isoformat()
    began = time.perf_counter()
    sources = [identity(ROOT / name) for name in
               ("PROTOCOL.json", "selfcheck_reference.py", "independent_reference.py")]
    source_record = {"protocol_id": PROTOCOL["protocol_id"],
                     "started_utc": started, "sources": sources,
                     "base_ref": "7e675161a3c9c8c3b7985389c7c63d41de622323",
                     "scope": PROTOCOL["scope"]}
    (ROOT / "SOURCE.json").write_text(
        json.dumps(source_record, indent=2, ensure_ascii=False) + "\n")
    result = {"protocol_id": PROTOCOL["protocol_id"], "started_utc": started,
              "source_identities": sources, "scope": PROTOCOL["scope"],
              "environment": {"python": sys.version, "platform": platform.platform(),
                              "mpmath": mpmath.__version__},
              "cases": [], "errors": [],
              "interpretation": PROTOCOL["tolerance_interpretation"]}
    try:
        if sources[-1]["git_blob"] != PROTOCOL["expected_reference_git_blob"]:
            raise RuntimeError("reference source identity mismatch")
        for case in PROTOCOL["cases"]:
            try:
                result["cases"].append(evaluate(case))
            except Exception:
                result["errors"].append({"case": case["id"],
                                         "traceback": traceback.format_exc()})
    except Exception:
        result["errors"].append({"case": "preflight", "traceback": traceback.format_exc()})
    rows = result["cases"]
    checks = [check for row in rows for check in row["comparisons"]]
    result["counts"] = {"completed_cases": len(rows),
                        "actual_quadratures": sum(row["actual_quadratures"] for row in rows),
                        "actual_density_spots": sum(row["actual_density_spots"] for row in rows),
                        "comparisons": len(checks),
                        "passed_comparisons": sum(check["passed"] for check in checks),
                        "failed_comparisons": sum(not check["passed"] for check in checks),
                        "errors": len(result["errors"])}
    result["maximum_absolute_discrepancy"] = (
        decimal(max(CTX.mpf(row["absolute_error"]) for row in checks)) if checks else None)
    result["elapsed_seconds"] = time.perf_counter()-began
    result["finished_utc"] = datetime.now(timezone.utc).isoformat()
    result["passed"] = (not result["errors"] and len(rows) == 3
                        and len(checks) == 33 and all(row["passed"] for row in checks))
    (ROOT / "RESULT.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({key: result[key] for key in
                      ("protocol_id", "counts", "passed", "maximum_absolute_discrepancy",
                       "elapsed_seconds")}, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
