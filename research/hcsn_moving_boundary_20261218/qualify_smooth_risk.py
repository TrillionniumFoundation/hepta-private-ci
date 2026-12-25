"""Run the smooth-risk protocol, keeping all accepted and rejected attempts."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import time

import mpmath as mp
import numpy as np
from scipy.special import ndtr
from smooth_risk import SmoothRiskChannel

ROOT = Path(__file__).resolve().parent


def source_identity():
    names = [
        "smooth_risk.py",
        "test_smooth_risk.py",
        "qualify_smooth_risk.py",
        "smooth_risk_protocol.json",
        "moving_boundary.py",
    ]
    return {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in names
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain previous attempts; use a fresh output path")
    cfg = json.loads((ROOT / "smooth_risk_protocol.json").read_text())
    sources, started = source_identity(), time.perf_counter()
    records = []
    for name, boundary in cfg["cases"].items():
        record = {"name": name, "boundary": boundary, "attempts": []}
        for nodes, time_nodes in zip(cfg["spatial_nodes"], cfg["time_nodes"]):
            attempt = {"nodes": nodes, "time_nodes": time_nodes}
            begin = time.perf_counter()
            try:
                model = SmoothRiskChannel(
                    cfg["times"],
                    boundary,
                    cfg["drift"],
                    cfg["sigma"],
                    discount=cfg["discount"],
                    nodes=nodes,
                    time_nodes=time_nodes,
                    cutoff=cfg["cutoff"],
                    mass_tolerance=cfg["mass_tolerance"],
                    minimum_gap=cfg["minimum_one_minus_k"],
                )
                attempt["normalization"] = asdict(model.normalization)
                attempt["values"] = [asdict(model.evaluate(x)) for x in cfg["margins"]]
                attempt["contact_values"] = [
                    asdict(model.evaluate(x)) for x in cfg["contact_margins"]
                ]
                attempt["quadratic_coefficient"] = (
                    model.normalization.survival_slope
                    / (model.sigma**2 * model.normalization.c_integral)
                )
                attempt["contact_ratios"] = [
                    (1 - r["value"]) / r["margin"] ** 2
                    for r in attempt["contact_values"]
                ]
                attempt["accepted"] = True
            except (ArithmeticError, ValueError) as error:
                attempt.update(accepted=False, error=str(error))
            attempt["wall_seconds"] = time.perf_counter() - begin
            record["attempts"].append(attempt)
        checks = {"both_grids_accepted": all(r["accepted"] for r in record["attempts"])}
        if checks["both_grids_accepted"]:
            coarse, fine = record["attempts"]
            values = [r["value"] for r in fine["values"]]
            difference = max(
                abs(a["value"] - b["value"])
                for a, b in zip(coarse["values"], fine["values"])
            )
            norm_difference = max(
                abs(coarse["normalization"][k] - fine["normalization"][k])
                for k in [
                    "survival_slope",
                    "discounted_deficit_slope",
                    "c_integral",
                    "k",
                ]
            )
            contact_error = abs(
                fine["contact_ratios"][-1] / fine["quadratic_coefficient"] - 1
            )
            record.update(
                value_refinement_error=difference,
                normalization_refinement_error=norm_difference,
                final_contact_relative_error=contact_error,
            )
            checks.update(
                range=min(values) >= -1e-8 and max(values) <= 1 + 1e-8,
                monotone=all(b - a <= 2e-8 for a, b in zip(values, values[1:])),
                values_refined=difference <= cfg["value_refinement_tolerance"],
                normalization_refined=norm_difference
                <= cfg["normalization_refinement_tolerance"],
                quadratic_contact=contact_error
                <= cfg["contact_quadratic_relative_tolerance"],
            )
        record["checks"] = {k: bool(v) for k, v in checks.items()}
        record["passed"] = bool(all(checks.values()))
        records.append(record)
        print(json.dumps({"case": name, "passed": record["passed"]}), flush=True)
    mp.mp.dps = cfg["reference_decimal_digits"]
    affine = []
    for a, sigma, horizon in cfg["affine_reference_cases"]:
        attempt = {
            "drift": a,
            "sigma": sigma,
            "horizon": horizon,
            "discount": cfg["discount"],
        }
        try:
            model = SmoothRiskChannel(
                [0, horizon], [0, 0], a, sigma, discount=cfg["discount"], time_nodes=64
            )
            am, sm, tm, qm = map(mp.mpf, [a, sigma, horizon, cfg["discount"]])
            z, root = am * mp.sqrt(tm) / sm, mp.sqrt(am * am + 2 * qm * sm * sm)
            d = root * mp.sqrt(tm) / sm
            phi = lambda v: mp.exp(-v * v / 2) / mp.sqrt(2 * mp.pi)
            expected_a = 2 * phi(z) / (sm * mp.sqrt(tm)) + 2 * am * mp.ncdf(z) / (
                sm * sm
            )
            expected_b = (am + root * (2 * mp.ncdf(d) - 1)) / (sm * sm) + 2 * phi(d) / (
                sm * mp.sqrt(tm)
            )
            norm = model.normalization
            error = max(
                abs(norm.survival_slope / float(expected_a) - 1),
                abs(norm.discounted_deficit_slope / float(expected_b) - 1),
            )
            attempt.update(
                normalization=asdict(norm),
                reference_a=mp.nstr(expected_a, 100),
                reference_b=mp.nstr(expected_b, 100),
                max_relative_error=error,
                passed=bool(error <= cfg["affine_closed_form_relative_tolerance"]),
            )
        except (ArithmeticError, ValueError) as error:
            attempt.update(passed=False, error=str(error))
        affine.append(attempt)
    qcfg = cfg["flat_zero_discount_limit"]
    x = np.array(qcfg["margins"])
    z = x / (qcfg["sigma"] * np.sqrt(qcfg["horizon"]))
    limit = 2 * ((1 - z * z) * ndtr(-z) + z * np.exp(-z * z / 2) / np.sqrt(2 * np.pi))
    small_q = []
    for q in qcfg["q_values"]:
        try:
            model = SmoothRiskChannel(
                [0, qcfg["horizon"]],
                [0, 0],
                0.0,
                qcfg["sigma"],
                discount=q,
                time_nodes=64,
            )
            values = [asdict(model.evaluate(v)) for v in x]
            error = max(
                abs(row["value"] - float(ref)) for row, ref in zip(values, limit)
            )
            small_q.append(
                {
                    "discount": q,
                    "normalization": asdict(model.normalization),
                    "values": values,
                    "max_limit_error": error,
                    "accepted": True,
                }
            )
        except (ArithmeticError, ValueError) as error:
            small_q.append({"discount": q, "accepted": False, "error": str(error)})
    small_q_passed = all(r["accepted"] for r in small_q)
    if small_q_passed:
        small_q_passed = (
            small_q[-1]["max_limit_error"] < small_q[0]["max_limit_error"]
            and small_q[-1]["max_limit_error"] <= qcfg["maximum_last_q_error"]
        )
    unchanged = sources == source_identity()
    passed = all(r["passed"] for r in records + affine) and small_q_passed and unchanged
    result = {
        "schema": "hepta.hcsn.smooth-stopping-risk.results.v1",
        "passed": bool(passed),
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - started,
        "source_sha256": sources,
        "sources_unchanged": unchanged,
        "protocol": cfg,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "mpmath_dps": mp.mp.dps,
        },
        "records": records,
        "affine_reference": affine,
        "small_q": small_q,
        "small_q_passed": bool(small_q_passed),
        "interpretation": "Empirical FP64 qualification plus 120-digit affine references; not a uniform error bound or a debt/equity contract result.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
