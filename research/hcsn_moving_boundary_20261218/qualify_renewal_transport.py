"""Frozen renewal qualification: refined quadrature, exact moments and events."""

import argparse
import hashlib
import json
import math
import platform
from datetime import UTC, datetime
from pathlib import Path

import mpmath as mp
import numpy as np
from scipy.stats import beta

from renewal_event_sampler import simulate_renewal
from renewal_transport import affine_hit_density, renewal_transport

ROOT = Path(__file__).resolve().parent


def affine_reference(case, protocol):
    """Independent high-precision finite count law from Laplace convolution."""
    mp.mp.dps = protocol["high_precision_digits"]
    x, xr, a, sigma, horizon, delay = map(
        mp.mpf,
        map(
            str,
            [
                protocol["initial_margin"],
                protocol["reset_margin"],
                case["affine_relative_drift"],
                protocol["sigma"],
                protocol["times"][-1],
                protocol["refractory"],
            ],
        ),
    )
    upper = 1 + int(mp.floor(horizon / delay))
    tails = [mp.mpf(1)]
    for number in range(1, upper + 2):
        t = horizon - (number - 1) * delay
        if t <= 0:
            tails.append(mp.mpf(0))
        else:
            distance = x + (number - 1) * xr
            scale = sigma * mp.sqrt(t)

            def cdf(z):
                return mp.erfc(-z / mp.sqrt(2)) / 2

            probability = cdf(-(distance + a * t) / scale) + mp.exp(
                -2 * a * distance / sigma**2
            ) * cdf((-distance + a * t) / scale)
            tails.append(probability)
    mean = sum(tails[1:])
    second = sum((2 * n - 1) * tails[n] for n in range(1, len(tails)))
    return {
        "mean_count": float(mean),
        "second_moment": float(second),
        "variance": float(second - mean**2),
        "count_probabilities": [
            float(tails[n] - tails[n + 1]) for n in range(upper + 1)
        ],
        "mean_count_100_digit": mp.nstr(mean, 100),
    }


def serializable_result(result):
    return {
        key: (value.tolist() if isinstance(value, np.ndarray) else value)
        for key, value in result.items()
        if not key.startswith("reset_first_hit")
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--protocol", default="renewal_validation/protocol_v1.json")
    args = parser.parse_args()
    if len(args.source_commit) != 40 or any(
        c not in "0123456789abcdef" for c in args.source_commit
    ):
        raise ValueError("full source commit SHA required")
    if args.output.exists():
        raise FileExistsError("preserve earlier attempts: choose a new output filename")
    protocol_path = ROOT / args.protocol
    protocol = json.loads(protocol_path.read_text())
    sources = [
        "renewal_transport.py",
        "renewal_event_sampler.py",
        "qualify_renewal_transport.py",
        args.protocol,
        "moving_boundary.py",
    ]
    report = {
        "profile": protocol["profile"],
        "source_commit": args.source_commit,
        "started_at_utc": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "source_sha256": {
            p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sources
        },
        "protocol": protocol,
        "cases": [],
        "all_checks_passed": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    prior = None
    if "prior_evidence" in protocol:
        specification = protocol["prior_evidence"]
        prior_path = ROOT / specification["path"]
        if (
            hashlib.sha256(prior_path.read_bytes()).hexdigest()
            != specification["sha256"]
        ):
            raise ValueError("prior evidence identity changed")
        prior = json.loads(prior_path.read_text())
        for path, expected_pair in specification.get(
            "operator_sha256_pairs", {}
        ).items():
            if [
                prior["source_sha256"][path],
                report["source_sha256"][path],
            ] != expected_pair:
                raise ValueError(
                    f"unapproved operator source identity for reused grid: {path}"
                )
        if (
            prior["source_sha256"]["moving_boundary.py"]
            != report["source_sha256"]["moving_boundary.py"]
        ):
            raise ValueError("base numerical operator changed while reusing a grid")
        same_fields = [
            "times",
            "initial_margin",
            "reset_margin",
            "drift",
            "sigma",
            "refractory",
            "cutoff",
            "cases",
            "monte_carlo_paths_per_case",
            "acceptance",
            "family_alpha_mean",
            "family_alpha_affine_histogram",
        ]
        if any(prior["protocol"][key] != protocol[key] for key in same_fields):
            raise ValueError(
                "reused evidence must keep the physical panel and acceptance criteria"
            )
        if (
            prior["source_sha256"]["renewal_event_sampler.py"]
            != report["source_sha256"]["renewal_event_sampler.py"]
        ):
            raise ValueError(
                "event sampler changed; old samples cannot be silently reused"
            )
        report["prior_evidence"] = specification

    def save():
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")

    save()
    limits = protocol["acceptance"]
    times = np.array(protocol["times"])
    horizon, delay = times[-1], protocol["refractory"]
    total_cases = len(protocol["cases"])
    histogram_bins = sum(
        1 + int(1 + math.floor(horizon / delay))
        for c in protocol["cases"]
        if "affine_relative_drift" in c
    )
    for case in protocol["cases"]:
        row = {"case": case, "grids": [], "checks": {}}
        report["cases"].append(row)
        accepted = {}
        prior_case = None
        if prior is not None:
            prior_case = next(item for item in prior["cases"] if item["case"] == case)
            if case["name"] not in protocol.get(
                "case_selection", [c["name"] for c in protocol["cases"]]
            ):
                if not prior_case["passed"]:
                    raise ValueError(
                        "only a previously qualified case may be carried forward"
                    )
                row.update(
                    passed=True,
                    checks=prior_case["checks"],
                    errors=prior_case["errors"],
                    reused_entire_case=protocol["prior_evidence"],
                )
                save()
                print(
                    json.dumps({"case": case["name"], "reused_prior_pass": True}),
                    flush=True,
                )
                continue
            reused_intervals, reused_nodes = protocol.get("reuse_grid", [256, 384])
            previous = next(
                item
                for item in prior_case["grids"]
                if item["intervals"] == reused_intervals
                and item["nodes"] == reused_nodes
                and item["status"] == "computed"
            )
            accepted[(reused_intervals, reused_nodes)] = {
                key: np.asarray(value) if isinstance(value, list) else value
                for key, value in previous["result"].items()
            }
            row["reused_grid"] = {
                "intervals": reused_intervals,
                "nodes": reused_nodes,
                "source": protocol["prior_evidence"],
            }
        grid_specs = [
            (n, protocol["space_nodes"][0]) for n in protocol["time_intervals"]
        ]
        grid_specs.append((protocol["time_intervals"][-1], protocol["space_nodes"][1]))
        if "additional_grids" in protocol:
            grid_specs = [tuple(item) for item in protocol["additional_grids"]]
        for intervals, nodes in grid_specs:
            attempt = {"intervals": intervals, "nodes": nodes}
            row["grids"].append(attempt)
            t = np.linspace(0, horizon, intervals + 1)
            boundary = np.interp(t, times, case["boundary"])
            try:
                result = renewal_transport(
                    t,
                    boundary,
                    protocol["initial_margin"],
                    protocol["reset_margin"],
                    protocol["drift"],
                    protocol["sigma"],
                    delay,
                    nodes=nodes,
                    cutoff=protocol["cutoff"],
                )
                attempt.update(status="computed", result=serializable_result(result))
                accepted[(intervals, nodes)] = result
            except (ArithmeticError, ValueError, RuntimeError) as exc:
                attempt.update(
                    status="rejected", error_type=type(exc).__name__, error=str(exc)
                )
            save()
        try:
            coarse_time = accepted[
                (protocol["time_intervals"][-2], protocol["space_nodes"][0])
            ]
            fine_space_low = accepted[
                (protocol["time_intervals"][-1], protocol["space_nodes"][0])
            ]
            fine = accepted[
                (protocol["time_intervals"][-1], protocol["space_nodes"][1])
            ]
            row["errors"] = {
                "time_mean_absolute": abs(
                    coarse_time["mean_count"] - fine_space_low["mean_count"]
                ),
                "space_mean_absolute": abs(
                    fine_space_low["mean_count"] - fine["mean_count"]
                ),
                "space_flux_absolute": float(
                    np.max(
                        abs(fine_space_low["event_intensity"] - fine["event_intensity"])
                    )
                ),
                "mass_absolute": abs(fine["mass_residual"]),
                "count_identity_absolute": abs(fine["count_identity_residual"]),
            }
            for key, threshold in [
                ("time_mean_absolute", "finest_time_refinement_absolute"),
                ("space_mean_absolute", "finest_space_mean_absolute"),
                ("space_flux_absolute", "finest_space_flux_absolute"),
                ("mass_absolute", "mass_and_count_residual_absolute"),
                ("count_identity_absolute", "mass_and_count_residual_absolute"),
            ]:
                row["checks"][key] = bool(row["errors"][key] <= limits[threshold])
            if "affine_relative_drift" in case:
                ref = affine_reference(case, protocol)
                row["affine_reference"] = ref
                row["errors"]["affine_mean_absolute"] = abs(
                    fine["mean_count"] - ref["mean_count"]
                )
                flux = affine_hit_density(
                    protocol["initial_margin"],
                    case["affine_relative_drift"],
                    protocol["sigma"],
                    fine["times"][1:],
                )
                row["errors"]["affine_flux_absolute"] = float(
                    np.max(abs(flux - fine["initial_first_hit_density"][1:]))
                )
                row["checks"]["affine_mean"] = bool(
                    row["errors"]["affine_mean_absolute"]
                    <= limits["affine_mean_reference_absolute"]
                )
                row["checks"]["affine_flux"] = bool(
                    row["errors"]["affine_flux_absolute"]
                    <= limits["affine_first_hit_flux_absolute"]
                )
            if prior_case is None:
                sample = simulate_renewal(
                    times,
                    case["boundary"],
                    protocol["initial_margin"],
                    protocol["reset_margin"],
                    protocol["drift"],
                    protocol["sigma"],
                    delay,
                    paths=protocol["monte_carlo_paths_per_case"],
                    seed=case["seed"],
                )
            else:
                sample = prior_case["event_monte_carlo"]
                row["sample_reused_from_prior"] = protocol["prior_evidence"]
            row["event_monte_carlo"] = sample
            radius = sample["pathwise_event_bound"] * math.sqrt(
                math.log(2 * total_cases / protocol["family_alpha_mean"])
                / (2 * sample["paths"])
            )
            row["mc_hoeffding_radius"] = radius
            row["errors"]["mc_mean_absolute"] = abs(
                sample["mean_count"] - fine["mean_count"]
            )
            row["checks"]["mc_mean"] = bool(row["errors"]["mc_mean_absolute"] <= radius)
            if "affine_reference" in row:
                bin_alpha = protocol["family_alpha_affine_histogram"] / histogram_bins
                histogram = []
                for count, (observed, truth) in enumerate(
                    zip(
                        sample["count_histogram"],
                        ref["count_probabilities"],
                        strict=True,
                    )
                ):
                    lower = (
                        0.0
                        if observed == 0
                        else float(
                            beta.ppf(
                                bin_alpha / 2, observed, sample["paths"] - observed + 1
                            )
                        )
                    )
                    upper = (
                        1.0
                        if observed == sample["paths"]
                        else float(
                            beta.ppf(
                                1 - bin_alpha / 2,
                                observed + 1,
                                sample["paths"] - observed,
                            )
                        )
                    )
                    histogram.append(
                        {
                            "count": count,
                            "observed": observed,
                            "reference": truth,
                            "lower": lower,
                            "upper": upper,
                            "covers": bool(lower <= truth <= upper),
                        }
                    )
                row["affine_histogram_intervals"] = histogram
                row["checks"]["affine_histogram_family_coverage"] = all(
                    b["covers"] for b in histogram
                )
        except (ArithmeticError, ValueError, KeyError, RuntimeError) as exc:
            row["qualification_error"] = {
                "type": type(exc).__name__,
                "message": str(exc),
            }
            row["checks"]["completed"] = False
        row["passed"] = bool(row["checks"]) and all(row["checks"].values())
        save()
        print(
            json.dumps(
                {
                    "case": case["name"],
                    "passed": row["passed"],
                    "errors": row.get("errors", {}),
                }
            ),
            flush=True,
        )
    report["finished_at_utc"] = datetime.now(UTC).isoformat()
    report["source_sha256_end"] = {
        p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sources
    }
    report["source_unchanged"] = report["source_sha256"] == report["source_sha256_end"]
    report["all_checks_passed"] = report["source_unchanged"] and all(
        row["passed"] for row in report["cases"]
    )
    save()
    print(
        json.dumps(
            {
                "all_checks_passed": report["all_checks_passed"],
                "output": str(args.output),
            }
        ),
        flush=True,
    )
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
