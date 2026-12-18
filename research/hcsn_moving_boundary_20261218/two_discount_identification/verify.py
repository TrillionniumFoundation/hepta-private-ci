"""Frozen independent-density and differential checks; publish before execution."""

import argparse
import hashlib
import json
import platform
import re
import sys
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path

import mpmath as mp
import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE_NAMES = (
    "inverse.py",
    "test_inverse.py",
    "verify.py",
    "protocol.json",
    "README.md",
)


def hashes():
    return {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in SOURCE_NAMES
    }


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def independent_reference(case, precision, *, covariance):
    with mp.workdps(precision):
        x, a, sigma, q1, q2 = [
            mp.mpf(case[k])
            for k in ("distance", "drift", "sigma", "discount1", "discount2")
        ]
        s = sigma**2
        qs = [q1, q2, 2 * q1, q1 + q2, 2 * q2] if covariance else [q1, q2]
        moments, estimates = [], []
        for q in qs:
            effective_square = a * a + 2 * q * s
            mode = (
                2 * x * x / (3 * s + mp.sqrt(9 * s * s + 4 * effective_square * x * x))
            )
            mean = x / mp.sqrt(effective_square)

            def integrand(t, discount=q):
                if t == 0 or mp.isinf(t):
                    return mp.mpf(0)
                return (
                    x
                    / (sigma * mp.sqrt(2 * mp.pi * t**3))
                    * mp.exp(-((x + a * t) ** 2) / (2 * s * t) - discount * t)
                )

            value, estimate = mp.quad(
                integrand, [0, mode / 8, mode, mean, 8 * mean, mp.inf], error=True
            )
            moments.append(value)
            estimates.append(estimate)
        cov = None
        if covariance:
            cov = [
                [moments[2] - moments[0] ** 2, moments[3] - moments[0] * moments[1]],
                [moments[3] - moments[0] * moments[1], moments[4] - moments[1] ** 2],
            ]
        return {"moments": moments, "covariance": cov, "error_estimates": estimates}


def reference_record(reference, precision):
    return {
        "working_decimal_precision": precision,
        "moments": [mp.nstr(v, precision) for v in reference["moments"]],
        "covariance": None
        if reference["covariance"] is None
        else [[mp.nstr(v, precision) for v in row] for row in reference["covariance"]],
        "quadrature_error_estimates": [
            mp.nstr(v, 12) for v in reference["error_estimates"]
        ],
    }


def agreement(references, precision):
    with mp.workdps(precision + 20):
        first, last = references[0], references[-1]
        left, right = list(first["moments"]), list(last["moments"])
        if first["covariance"] is not None:
            left.extend(v for row in first["covariance"] for v in row)
            right.extend(v for row in last["covariance"] for v in row)
        return max(abs(a - b) / abs(b) for a, b in zip(left, right))


def inverse_options(case):
    return {k: case[k] for k in ("distance", "discount1", "discount2")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        parser.error("--source-commit must be a full published commit")
    args.output.mkdir(parents=True, exist_ok=False)
    before, started = hashes(), time.perf_counter()
    cfg = json.loads((ROOT / "protocol.json").read_text())
    identity = {
        "published_source_commit": args.source_commit,
        "source_sha256": before,
        "started_utc": datetime.now(UTC).isoformat(),
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "mpmath": mp.__version__,
        },
        "scope": "Correctness only; elapsed time is provenance, not performance evidence.",
    }
    write_json(args.output / "started.json", identity)
    sys.path.insert(0, str(ROOT))
    from inverse import (
        inverse_jacobian,
        inverse_parameters,
        log_probability_jacobian,
        observation_moments,
    )

    precisions = cfg["working_decimal_precisions"]
    rows = {}

    def stage(name, operation):
        try:
            value = operation()
        except Exception as failure:  # noqa: BLE001 - retain every frozen case failure
            value = {
                "passed": False,
                "error_type": type(failure).__name__,
                "error": str(failure),
                "traceback": traceback.format_exc(),
            }
        rows[name] = value
        write_json(args.output / f"{name}.json", value)
        print(json.dumps({"case": name, "passed": value["passed"]}), flush=True)

    def density_case(case):
        refs = [independent_reference(case, p, covariance=True) for p in precisions]
        precision_error = agreement(refs, max(precisions))
        probabilities = np.array([float(v) for v in refs[-1]["moments"][:2]])
        covariance = np.array(
            [[float(v) for v in row] for row in refs[-1]["covariance"]]
        )
        parameters = inverse_parameters(*probabilities, **inverse_options(case))
        means, observed_covariance = observation_moments(
            **inverse_options(case), drift=case["drift"], sigma=case["sigma"]
        )
        drift_error = float(abs(parameters[0] - case["drift"]))
        sigma_error = float(abs(parameters[1] / case["sigma"] - 1))
        mean_error = float(np.max(np.abs(means - probabilities) / probabilities))
        cov_error = float(np.max(np.abs(observed_covariance - covariance)))
        cov_relative = float(
            np.max(np.abs(observed_covariance - covariance) / covariance)
        )
        jac = inverse_jacobian(*probabilities, **inverse_options(case))
        asymptotic = jac @ covariance @ jac.T
        naive = jac @ np.diag(np.diag(covariance)) @ jac.T
        return {
            "case": case,
            "probabilities": probabilities.tolist(),
            "parameters": parameters.tolist(),
            "drift_absolute_error": drift_error,
            "sigma_relative_error": sigma_error,
            "mean_relative_error": mean_error,
            "covariance_absolute_error": cov_error,
            "covariance_relative_error": cov_relative,
            "observed_covariance": observed_covariance.tolist(),
            "reference_covariance": covariance.tolist(),
            "observation_correlation": float(
                covariance[0, 1] / np.sqrt(covariance[0, 0] * covariance[1, 1])
            ),
            "asymptotic_parameter_covariance_coefficient": asymptotic.tolist(),
            "incorrect_diagonal_only_coefficient": naive.tolist(),
            "asymptotic_note": "Large-N delta-method covariance is this coefficient / N; this is not the actual distribution of a single-trajectory inverse.",
            "precision_agreement_relative_error": str(precision_error),
            "references": [reference_record(r, p) for r, p in zip(refs, precisions)],
            "passed": bool(
                precision_error <= mp.mpf(cfg["precision_agreement_relative_tolerance"])
                and drift_error <= cfg["drift_absolute_tolerance"]
                and sigma_error <= cfg["sigma_relative_tolerance"]
                and mean_error <= cfg["mean_relative_tolerance"]
                and cov_error <= cfg["covariance_absolute_tolerance"]
                and cov_relative <= cfg["covariance_relative_tolerance"]
            ),
        }

    for case in cfg["density_cases"]:
        stage(f"density_{case['name']}", lambda case=case: density_case(case))

    def jacobian_case(name):
        dependency = rows[f"density_{name}"]
        if "probabilities" not in dependency:
            raise ArithmeticError("independent density reference did not complete")
        case = dependency["case"]
        first, second = probability = np.array(dependency["probabilities"])
        q1, q2 = case["discount1"], case["discount2"]
        steps = cfg["jacobian_step_fraction"] * np.array(
            [
                min(first - second, 1 - first, second ** (q1 / q2) - first),
                min(second, first - second, second - first ** (q2 / q1)),
            ]
        )
        if np.any(steps <= 0):
            raise ArithmeticError("finite difference domain step is not positive")
        numerical = np.empty((2, 2))
        for column, h in enumerate(steps):
            shift = np.zeros(2)
            shift[column] = h
            values = [
                inverse_parameters(*(probability + k * shift), **inverse_options(case))
                for k in (-2, -1, 1, 2)
            ]
            numerical[:, column] = (
                values[0] - 8 * values[1] + 8 * values[2] - values[3]
            ) / (12 * h)
        analytic = inverse_jacobian(*probability, **inverse_options(case))
        error = float(np.max(np.abs(analytic - numerical) / (1 + np.abs(analytic))))
        return {
            "case": case,
            "steps": steps.tolist(),
            "analytic": analytic.tolist(),
            "finite_difference": numerical.tolist(),
            "scaled_absolute_error": error,
            "passed": error <= cfg["jacobian_scaled_absolute_tolerance"],
        }

    for name in cfg["jacobian_case_names"]:
        stage(f"jacobian_{name}", lambda name=name: jacobian_case(name))

    def near_case(case):
        refs = [independent_reference(case, p, covariance=False) for p in precisions]
        precision_error = agreement(refs, max(precisions))
        probabilities = np.array([float(v) for v in refs[-1]["moments"]])
        observed = inverse_parameters(*probabilities, **inverse_options(case))
        with mp.workdps(100):
            a_log, b_log = [-mp.log(mp.mpf(float(v))) for v in probabilities]
            x, q1, q2 = [
                mp.mpf(case[k]) for k in ("distance", "discount1", "discount2")
            ]
            denominator = a_log * b_log * (b_log - a_log)
            exact_input = [
                x * (q2 * a_log * a_log - q1 * b_log * b_log) / denominator,
                mp.sqrt(2 * x * x * (q2 * a_log - q1 * b_log) / denominator),
            ]
            exact_text = [mp.nstr(v, 100) for v in exact_input]
            exact_values = np.array([float(v) for v in exact_input])
        physical = np.array([case["drift"], case["sigma"]])
        physical_error = float(np.max(np.abs(observed - physical) / np.abs(physical)))
        numerical_error = float(
            np.max(np.abs(observed - exact_values) / (1 + np.abs(exact_values)))
        )
        sensitivity = np.abs(
            log_probability_jacobian(*probabilities, **inverse_options(case))
        ).sum(axis=1)
        return {
            "case": case,
            "probabilities": probabilities.tolist(),
            "parameters": observed.tolist(),
            "physical_parameter_relative_error": physical_error,
            "exact_input_inverse_reference": exact_text,
            "exact_input_scaled_absolute_error": numerical_error,
            "input_quantization_parameter_error": (exact_values - physical).tolist(),
            "relative_probability_to_absolute_parameter_sensitivity": sensitivity.tolist(),
            "precision_agreement_relative_error": str(precision_error),
            "references": [reference_record(r, p) for r, p in zip(refs, precisions)],
            "passed": bool(
                precision_error <= mp.mpf(cfg["precision_agreement_relative_tolerance"])
                and physical_error
                <= cfg["near_discount_physical_parameter_relative_tolerance"]
                and numerical_error
                <= cfg["near_discount_exact_input_scaled_absolute_tolerance"]
            ),
        }

    for case in cfg["near_discount_cases"]:
        stage(f"near_{case['name']}", lambda case=case: near_case(case))

    def rejection_case(name):
        options = {"distance": 0.2, "discount1": 0.5, "discount2": 1.0}
        pair = (0.8, 0.7)
        choices = {
            "probability_zero": ((0.5, 0.0), {}),
            "probability_one": ((1.0, 0.5), {}),
            "probability_order": ((0.5, 0.5), {}),
            "zero_diffusion_boundary": ((0.5, 0.25), {}),
            "infeasible_diffusion": ((0.5, 0.1), {}),
            "unresolved_diffusion_boundary": (
                (0.5, float(np.nextafter(0.25, 1.0))),
                {},
            ),
            "unresolved_probability_gap": ((0.6, float(np.nextafter(0.6, 0.0))), {}),
            "unresolved_discount_gap": (
                (0.6, float(np.nextafter(0.6, 0.0))),
                {"discount1": 1.0, "discount2": float(np.nextafter(1.0, np.inf))},
            ),
            "nonpositive_distance": (pair, {"distance": 0.0}),
            "discount_order": (pair, {"discount2": 0.5}),
            "unrepresentable_parameters": (
                (0.8, 0.5),
                {"distance": 1e308, "discount1": 1.0, "discount2": 4.0},
            ),
        }
        pair, changed = choices[name]
        options.update(changed)
        try:
            result = inverse_parameters(*pair, **options)
            return {
                "name": name,
                "probabilities": list(pair),
                "options": options,
                "unexpected_result": result.tolist(),
                "passed": False,
            }
        except (ValueError, ArithmeticError) as failure:
            return {
                "name": name,
                "probabilities": list(pair),
                "options": options,
                "error_type": type(failure).__name__,
                "error": str(failure),
                "passed": True,
            }

    for name in cfg["expected_rejections"]:
        stage(f"rejection_{name}", lambda name=name: rejection_case(name))
    near_rows = [rows[f"near_{case['name']}"] for case in cfg["near_discount_cases"]]
    growth = {"passed": False}
    if all(
        "relative_probability_to_absolute_parameter_sensitivity" in row
        for row in near_rows
    ):
        sensitivities = np.array(
            [
                row["relative_probability_to_absolute_parameter_sensitivity"]
                for row in near_rows
            ]
        )
        ratio = sensitivities[-1] / sensitivities[0]
        growth = {
            "values": sensitivities.tolist(),
            "last_to_first_ratio": ratio.tolist(),
            "passed": bool(
                np.all(np.diff(sensitivities, axis=0) > 0)
                and np.all(ratio >= cfg["minimum_sensitivity_growth"])
            ),
        }
    after = hashes()
    summary = {
        **identity,
        "finished_utc": datetime.now(UTC).isoformat(),
        "source_end_sha256": after,
        "source_unchanged": before == after,
        "wall_seconds": time.perf_counter() - started,
        "cases": rows,
        "near_discount_sensitivity_growth": growth,
        "passed": before == after
        and growth["passed"]
        and all(row["passed"] for row in rows.values()),
        "precision_note": "Working precision, agreement and quadrature estimates are not rigorous interval bounds.",
        "interpretation": cfg["interpretation"],
    }
    write_json(args.output / "summary.json", summary)
    print(
        json.dumps({"passed": summary["passed"], "case_count": len(rows)}), flush=True
    )
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
