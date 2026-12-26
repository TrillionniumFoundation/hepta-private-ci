"""Post-hoc algebra on frozen sparse forward records, without model execution."""

import argparse
import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path

EXPECTED_RAW_SHA = "46b617aecc17835135d798071f0e3ce252def3bc507c580f09bae1f27a3af02d"
HERE = Path(__file__).resolve().parent


def analyze_case(result, protocol):
    n = len(protocol["times"]) - 1
    h = protocol["times"][-1] / n
    increments = [
        h**1.5 / (6 * (math.sqrt(k) + math.sqrt(k + 1)) ** 3) for k in range(n)
    ]
    errors = [math.fsum(increments[:m]) for m in range(n + 1)]
    beta = result["new_beta"]
    intensity = result["new_intensity"]
    count_weights = result["count_weights"]
    units = result["unit_cohorts"]
    delta = min([1.0] + [value / h for value in count_weights[1:-1]])
    if not 0 < delta <= 1:
        raise ValueError("the saved internal count reserve must be in (0, 1]")
    uniform_bound = (2 - delta) / delta
    reconstructed = [h + beta[j] * errors[n - j] for j in range(n + 1)]
    reconstructed[0] = reconstructed[-1] = h / 2
    count_residual = max(
        abs(a - b) for a, b in zip(reconstructed, count_weights, strict=True)
    )
    rows = []
    for index in range(n + 1):
        corrections, ratios = [], [1.0]
        for unit in units:
            j, release = unit["macro_index"], unit["release_index"]
            if index <= release:
                continue
            age_error = errors[index - release]
            coefficient = beta[j] * intensity[j]
            corrections.append(coefficient * age_error * unit["stored_flux"][index])
            denominator = h + beta[j] * age_error
            if denominator <= 0:
                raise ValueError("a saved reachable weight is not positive")
            ratios.append((h + abs(beta[j]) * age_error) / denominator)
        correction_sum = math.fsum(corrections)
        # Base is reconstructed from saved J and unit fluxes, not re-executed.
        base = intensity[index] - correction_sum
        absolute_sum = base + math.fsum(abs(value) for value in corrections)
        if intensity[index] < 0 or base < -1e-14:
            raise ValueError("the saved decomposition has an inconsistent sign")
        relative_condition = (
            absolute_sum / intensity[index] if intensity[index] > 0 else None
        )
        exact_weight_bound = max(ratios)
        rows.append(
            {
                "index": index,
                "saved_intensity": intensity[index],
                "reconstructed_base_flux": base,
                "signed_correction_sum": correction_sum,
                "absolute_component_sum": absolute_sum,
                "observed_relative_condition": relative_condition,
                "weight_ratio_bound": exact_weight_bound,
                "zero_output_interpretation": (
                    "relative condition undefined; retain absolute component sum"
                    if relative_condition is None
                    else None
                ),
                "bound_consistency": (
                    absolute_sum == 0
                    if relative_condition is None
                    else relative_condition <= exact_weight_bound + 1e-12
                    and exact_weight_bound <= uniform_bound + 1e-12
                ),
            }
        )
    observed = [
        row["observed_relative_condition"]
        for row in rows
        if row["observed_relative_condition"] is not None
    ]
    return {
        "case": result["case"]["name"],
        "internal_count_reserve": delta,
        "uniform_reserve_bound": uniform_bound,
        "maximum_weight_ratio_bound": max(row["weight_ratio_bound"] for row in rows),
        "maximum_observed_relative_condition": max(observed, default=None),
        "maximum_reconstructed_count_weight_difference": count_residual,
        "sqrt_trapezoid_errors": errors,
        "rows": rows,
        "algebraic_consistency": count_residual <= 1e-12
        and all(row["bound_consistency"] for row in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("existing derived output is never replaced")
    raw_path = HERE / "results/forward_v1/summary.json"
    raw = raw_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_RAW_SHA:
        raise ValueError("the forward summary is not the fixed input record")
    data = json.loads(raw)
    cases = [
        analyze_case(stage["result"], data["protocol"])
        for stage in data["stages"]
        if stage["name"].startswith("case_")
    ]
    if len(cases) != 3:
        raise ValueError("exactly the three declared saved cases are required")
    result = {
        "schema": "hepta.hcsn.sparse-conditioning-posthoc.v1",
        "recorded_utc": datetime.now(UTC).isoformat(),
        "scope": "Post-hoc algebra from previously saved forward records.",
        "raw_relative_path": str(raw_path.relative_to(HERE.parent)),
        "raw_sha256": digest,
        "raw_source_commit": data["source_commit"],
        "analysis_source_sha256": hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest(),
        "science_rerun": False,
        "model_imports": False,
        "cases": cases,
        "all_algebraic_checks_pass": all(
            case["algebraic_consistency"] for case in cases
        ),
        "limits": [
            "Base flux is reconstructed from saved output and saved unit fluxes.",
            "The ratios describe local summation, not total solver or VJP error.",
            "The panel does not introduce new paths, model evaluations or timing.",
            "Bounds are real-arithmetic statements; output ratios use stored FP64 values.",
            "The 1e-12 arithmetic tolerance is not a continuum error qualification.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {"output": str(args.output), "passed": result["all_algebraic_checks_pass"]}
        )
    )


if __name__ == "__main__":
    main()
