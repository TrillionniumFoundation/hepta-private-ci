"""High-precision independent density and derivative validation; no speed claim."""

import argparse
import hashlib
import json
import platform
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import mpmath as mp
import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE_NAMES = ("inverse.py", "test_inverse.py", "verify.py", "protocol.json")


def hashes():
    return {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in SOURCE_NAMES
    }


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def density_reference(case, precision):
    with mp.workdps(precision):
        x, q, a, sigma = (
            mp.mpf(str(case[key])) for key in ("distance", "discount", "drift", "sigma")
        )
        variance = sigma**2
        mode = 2 * x * x / (3 * variance + mp.sqrt(9 * variance**2 + 4 * a * a * x * x))
        mean = x / a
        points = [mp.mpf(0), mode / 8, mode, mean, 8 * mean, mp.inf]

        def density(t):
            if t == 0 or mp.isinf(t):
                return mp.mpf(0)
            return (
                x
                / (sigma * mp.sqrt(2 * mp.pi * t**3))
                * mp.exp(-((x + a * t) ** 2) / (2 * variance * t))
            )

        hit, hit_error = mp.quad(density, points, error=True)
        discounted, discounted_error = mp.quad(
            lambda t: mp.exp(-q * t) * density(t), points, error=True
        )
        return hit, discounted, hit_error, discounted_error


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    source_start = hashes()
    started = time.perf_counter()
    write_json(
        output / "started.json",
        {
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": source_start,
        },
    )
    sys.path.insert(0, str(ROOT))
    from inverse import inverse_parameters, inverse_jacobian, relative_condition_number

    cfg = json.loads((ROOT / "protocol.json").read_text())
    density_rows, jacobian_rows, stress_rows = [], [], []
    try:
        for index, case in enumerate(cfg["density_cases"]):
            precisions = cfg["mpmath_decimal_precisions"]
            references = [density_reference(case, digits) for digits in precisions]
            with mp.workdps(max(precisions) + 20):
                agreement = max(
                    abs(references[0][column] - references[-1][column])
                    / abs(references[-1][column])
                    for column in range(2)
                )
                precision_passed = agreement <= mp.mpf(
                    cfg["quadrature_precision_agreement_relative_tolerance"]
                )
            observed = inverse_parameters(
                float(references[-1][0]),
                float(references[-1][1]),
                distance=case["distance"],
                discount=case["discount"],
            )
            target = np.array([case["drift"], case["sigma"]])
            error = float(np.max(np.abs(observed - target) / target))
            row = {
                "case": case,
                "parameters": observed.tolist(),
                "parameter_relative_error": error,
                "precision_agreement_relative_error": str(agreement),
                "references": [
                    {
                        "working_decimal_precision": digits,
                        "F": mp.nstr(values[0], digits),
                        "G": mp.nstr(values[1], digits),
                        "quadrature_error_estimates": [
                            mp.nstr(values[2], 12),
                            mp.nstr(values[3], 12),
                        ],
                    }
                    for digits, values in zip(precisions, references)
                ],
                "passed": bool(
                    precision_passed
                    and error <= cfg["physical_parameter_relative_tolerance"]
                ),
            }
            density_rows.append(row)
            write_json(output / f"density_{index}.json", row)
            print(
                json.dumps(
                    {"panel": "density", "case": index, "passed": row["passed"]}
                ),
                flush=True,
            )
        for index, pair in enumerate(cfg["jacobian_probability_pairs"]):
            probability = np.array(pair, dtype=np.float64)
            f, g = probability
            step_size = 1e-4 * min(f, g, f - g, 1 - f)
            options = {
                "distance": cfg["jacobian_distance"],
                "discount": cfg["jacobian_discount"],
            }
            analytic = inverse_jacobian(*probability, **options)
            numerical = np.empty((2, 2))
            for column in range(2):
                displacement = np.zeros(2)
                displacement[column] = step_size
                vals = [
                    inverse_parameters(*(probability + k * displacement), **options)
                    for k in [-2, -1, 1, 2]
                ]
                numerical[:, column] = (
                    vals[0] - 8 * vals[1] + 8 * vals[2] - vals[3]
                ) / (12 * step_size)
            error = float(np.max(np.abs(analytic - numerical) / (1 + np.abs(analytic))))
            row = {
                "F": float(f),
                "G": float(g),
                "step": float(step_size),
                "analytic_jacobian": analytic.tolist(),
                "finite_difference_jacobian": numerical.tolist(),
                "scaled_absolute_error": error,
                "relative_condition_number": float(relative_condition_number(f, g)),
                "passed": bool(error <= cfg["jacobian_scaled_absolute_tolerance"]),
            }
            jacobian_rows.append(row)
            write_json(output / f"jacobian_{index}.json", row)
        for index, case in enumerate(cfg["stress_cases"]):
            f = (
                float(np.nextafter(1.0, 0.0))
                if case["F"] == "nextafter_1_down"
                else float(case["F"])
            )
            g = (
                float(np.nextafter(f, 0.0))
                if case["G"] == "nextafter_F_down"
                else float(case["G"])
            )
            x, q = cfg["jacobian_distance"], cfg["jacobian_discount"]
            with mp.workdps(cfg["stress_reference_decimal_precision"]):
                # Preserve binary64 inputs exactly, including their one-ulp gap.
                a_log, b_log = -mp.log(mp.mpf(f)), -mp.log(mp.mpf(g))
                gap = b_log - a_log
                variance = 2 * mp.mpf(q) * mp.mpf(x) ** 2 / (b_log * gap)
                reference = [
                    mp.mpf(q) * mp.mpf(x) * a_log / (b_log * gap),
                    mp.sqrt(variance),
                ]
                target = np.array([float(value) for value in reference])
                reference_text = [mp.nstr(value, 100) for value in reference]
            observed = inverse_parameters(f, g, distance=x, discount=q)
            error = float(np.max(np.abs(observed - target) / target))
            row = {
                "F": f,
                "G": g,
                "parameters": observed.tolist(),
                "reference": reference_text,
                "relative_error": error,
                "relative_condition_number": float(relative_condition_number(f, g)),
                "passed": bool(error <= cfg["stress_parameter_relative_tolerance"]),
            }
            stress_rows.append(row)
            write_json(output / f"stress_{index}.json", row)
        source_end = hashes()
        result = {
            "schema": "hepta.hcsn.perpetual-dual-risk-inverse.results.v1",
            "finished_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": source_start,
            "source_end_sha256": source_end,
            "source_unchanged": source_start == source_end,
            "wall_seconds": time.perf_counter() - started,
            "environment": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "mpmath": mp.__version__,
            },
            "density_cases": density_rows,
            "jacobian_cases": jacobian_rows,
            "stress_cases": stress_rows,
            "passed": source_start == source_end
            and all(
                row["passed"] for row in density_rows + jacobian_rows + stress_rows
            ),
            "precision_note": "100/130 decimal digits are working precisions; agreement and quadrature error estimates are not a rigorous interval bound.",
            "interpretation": cfg["interpretation"],
        }
        write_json(output / "summary.json", result)
        print(
            json.dumps(
                {"passed": result["passed"], "wall_seconds": result["wall_seconds"]}
            ),
            flush=True,
        )
        if not result["passed"]:
            raise ArithmeticError(
                "Frozen correctness criteria failed; all results retained"
            )
    except Exception:
        write_json(
            output / "failure.json",
            {
                "source_sha256": source_start,
                "wall_seconds": time.perf_counter() - started,
                "traceback": traceback.format_exc(),
            },
        )
        raise


if __name__ == "__main__":
    main()
