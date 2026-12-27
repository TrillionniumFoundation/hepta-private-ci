"""Frozen validation using direct correlated two-process bridge samples."""

import argparse
import hashlib
import json
import math
import platform
import sys
import time
import traceback
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import scipy
from scipy.special import ndtr
from scipy.stats import beta

ROOT = Path(__file__).resolve().parent
CODE = ROOT.parent
SOURCES = [
    ROOT / "protocol.json",
    Path(__file__).resolve(),
    CODE / "joint_gaussian.py",
    CODE / "test_joint_gaussian.py",
    CODE / "moving_boundary.py",
]


def hashes():
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in SOURCES
    }


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def sample_case(case, count, alpha, rng):
    t = np.array(case["times"])
    b = np.array(case["trend"])
    dt = np.diff(t)
    increments = rng.normal(size=(count, len(dt), 2)) * np.sqrt(dt)[None, :, None]
    brownian = increments.cumsum(axis=1)
    w, z = brownian[:, :, 0], brownian[:, :, 1]
    sa, sb, rho = (
        case[name] for name in ["sigma_state", "sigma_boundary", "correlation"]
    )
    a = case["state_initial"] + case["drift_state"] * t[1:] + sa * w
    boundary = (
        case["boundary_base"]
        + b[1:]
        + case["drift_boundary"] * t[1:]
        + sb * (rho * w + math.sqrt((1 - rho) * (1 + rho)) * z)
    )
    distance = a - boundary
    x = case["state_initial"] - case["boundary_base"] - b[0]
    distance = np.concatenate((np.full((count, 1), x), distance), axis=1)
    # Independent coefficient representation of the relative noise, not the
    # cancellation-safe scalar helper under test.
    variance_rate = (sa - rho * sb) ** 2 + sb**2 * (1 - rho) * (1 + rho)
    positive = np.maximum(distance, 0)
    segment_survival = -np.expm1(
        -2 * positive[:, :-1] * positive[:, 1:] / (variance_rate * dt)
    )
    conditional_hit = 1 - segment_survival.prod(axis=1)
    events = rng.random(count) < conditional_hit
    hits = int(events.sum())
    lower = 0.0 if hits == 0 else float(beta.ppf(alpha / 2, hits, count - hits + 1))
    upper = (
        1.0 if hits == count else float(beta.ppf(1 - alpha / 2, hits + 1, count - hits))
    )
    relative_noise = (
        a[:, -1]
        - boundary[:, -1]
        - (
            case["state_initial"]
            - case["boundary_base"]
            + (case["drift_state"] - case["drift_boundary"]) * t[-1]
            - b[-1]
        )
    )
    return {
        "samples": count,
        "hits": hits,
        "probability": hits / count,
        "confidence_interval": [lower, upper],
        "individual_alpha": alpha,
        "conditional_bridge_mean": float(conditional_hit.mean()),
        "conditional_bridge_standard_error": float(
            conditional_hit.std(ddof=1) / math.sqrt(count)
        ),
        "relative_variance_rate_independent_coefficients": variance_rate,
        "empirical_terminal_relative_variance": float(relative_noise.var(ddof=1)),
        "expected_terminal_relative_variance": variance_rate * t[-1],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Fresh output directory; existing paths are rejected.",
    )
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    initial_hashes = hashes()
    started = time.perf_counter()
    dump(
        output / "started.json",
        {
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": initial_hashes,
        },
    )
    sys.path.insert(0, str(CODE))
    from joint_gaussian import effective_diffusion, joint_first_passage

    protocol = json.loads((ROOT / "protocol.json").read_text())
    try:
        results = []
        streams = np.random.SeedSequence(protocol["random_seed"]).spawn(
            len(protocol["cases"])
        )
        alpha = protocol["family_alpha"] / len(protocol["cases"])
        for case, stream in zip(protocol["cases"], streams):
            case_started = time.perf_counter()
            numeric = []
            arguments = [
                case[key]
                for key in [
                    "times",
                    "trend",
                    "state_initial",
                    "boundary_base",
                    "drift_state",
                    "drift_boundary",
                    "sigma_state",
                    "sigma_boundary",
                    "correlation",
                ]
            ]
            for nodes in protocol["spatial_nodes"]:
                result = joint_first_passage(
                    *arguments,
                    discount=protocol["discount"],
                    nodes=nodes,
                    cutoff=protocol["cutoff"],
                )
                numeric.append(asdict(result))
            sigma = effective_diffusion(
                case["sigma_state"], case["sigma_boundary"], case["correlation"]
            )
            mc = sample_case(
                case,
                protocol["samples_per_stochastic_case"],
                alpha,
                np.random.default_rng(stream),
            )
            wrong_arguments = arguments[:-1] + [0.0]
            independent = joint_first_passage(
                *wrong_arguments,
                discount=protocol["discount"],
                nodes=protocol["spatial_nodes"][-1],
                cutoff=protocol["cutoff"],
            )
            risk = numeric[-1]["hit_probability"]
            refinement = max(
                abs(numeric[-1][key] - numeric[-2][key])
                for key in ["hit_probability", "survival_probability", "discounted_hit"]
            )
            row = {
                "case": case,
                "effective_diffusion": sigma,
                "quadrature": numeric,
                "last_refinement_max_absolute_difference": refinement,
                "monte_carlo": mc,
                "independent_boundary_counterfactual": asdict(independent),
                "independence_assumption_risk_bias": independent.hit_probability - risk,
                "checks": {
                    "within_monte_carlo_family_interval": bool(
                        mc["confidence_interval"][0]
                        <= risk
                        <= mc["confidence_interval"][1]
                    ),
                    "last_refinement": bool(
                        refinement <= protocol["last_refinement_absolute_tolerance"]
                    ),
                },
                "wall_seconds": time.perf_counter() - case_started,
            }
            if (
                len(set(case["trend"])) == 1
                and case["drift_state"] == case["drift_boundary"]
            ):
                x = case["state_initial"] - case["boundary_base"] - case["trend"][0]
                reflection = float(
                    2 * ndtr(-x / (sigma * math.sqrt(case["times"][-1])))
                )
                row["independent_reflection_probability"] = reflection
                row["reflection_absolute_difference"] = abs(reflection - risk)
                row["checks"]["reflection_identity"] = bool(
                    abs(reflection - risk) < 2e-10
                )
            dump(output / (case["name"] + ".json"), row)
            results.append(row)
            print(
                json.dumps(
                    {
                        "case": case["name"],
                        "risk": risk,
                        "mc": mc["probability"],
                        "bias_if_independent": row["independence_assumption_risk_bias"],
                        "checks": row["checks"],
                    }
                ),
                flush=True,
            )
        if initial_hashes != hashes():
            raise RuntimeError("Source changed during validation; reject attribution")
        summary = {
            "schema": "hepta.hcsn.joint-gaussian-validation-result.v1",
            "finished_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": initial_hashes,
            "environment": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "scipy": scipy.__version__,
                "device": "cpu",
            },
            "wall_seconds": time.perf_counter() - started,
            "results": results,
            "all_checks_pass": all(all(row["checks"].values()) for row in results),
            "interpretation": "Monte Carlo interval coverage and refinement are empirical checks; neither is a rigorous quadrature error bound.",
        }
        dump(output / "summary.json", summary)
        if not summary["all_checks_pass"]:
            raise ArithmeticError("One or more frozen protocol checks failed")
    except Exception:
        dump(
            output / "failure.json",
            {
                "source_sha256": initial_hashes,
                "wall_seconds": time.perf_counter() - started,
                "traceback": traceback.format_exc(),
            },
        )
        raise


if __name__ == "__main__":
    main()
