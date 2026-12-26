import argparse
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np


EXPECTED_RESULT_SHA256 = "5e0f63b2b8652afd7102bedc2dfde83b63b10c951628611987026109d1f48087"


def identity(path):
    payload = path.read_bytes()
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def residual(total, cohort, margins, variances, widths, logarithm):
    sample_count = total if cohort == "pooled" else total // 2
    assert sample_count >= 2
    return (
        margins - np.sqrt(2 * variances * logarithm / sample_count)
        - (7 * logarithm / 3) * widths / (sample_count - 1)
    )


def exact_sufficient(total, cohort, margin, variance, width):
    sample_count = total if cohort == "pooled" else total // 2
    remaining = margin - Fraction(7, 3) * width * Fraction(76, 5) / (sample_count - 1)
    return remaining > 0 and remaining ** 2 > 2 * variance * Fraction(76, 5) / sample_count


def import_plan(source_root):
    specification = importlib.util.spec_from_file_location("tail_final_reference", source_root / "reference.py")
    reference = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(reference)
    sys.modules["reference"] = reference
    specification = importlib.util.spec_from_file_location("tail_plan_under_review", source_root / "plan.py")
    plan = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(plan)
    return plan


def adversarial_helpers(plan):
    threshold_probability = Fraction(19, 20)
    probability_offset = Fraction(1, 2 ** 100)
    fixtures = [
        [((Fraction(-1), threshold_probability + offset), (Fraction(3), 1 - threshold_probability - offset))]
        for offset in (Fraction(0), probability_offset, -probability_offset)
    ]
    fixtures += [
        [((Fraction(-1), Fraction(1)),), ((Fraction(3), Fraction(1)),)],
        [((Fraction(0), Fraction(19, 20)), (Fraction(1), Fraction(1, 20))),
         ((Fraction(0), Fraction(19, 20)), (Fraction(2), Fraction(1, 20)))],
    ]
    fallback_count = 0
    for measures in fixtures:
        masses = {}
        for measure in measures:
            for loss, mass in measure:
                masses[loss] = masses.get(loss, Fraction()) + mass / len(measures)
        cumulative = Fraction()
        for loss in sorted(masses):
            cumulative += masses[loss]
            if cumulative >= threshold_probability:
                exact_threshold = loss
                break
        observed, evidence = plan.quantile(measures)
        assert observed == exact_threshold and evidence["exact_quantile_certified"]
        fallback_count += evidence["exact_CDF_fallbacks"]
    assert fallback_count >= 3
    helper_checks = 0
    for cohort in ("pooled", "iid", "ood"):
        for total in (4, 8, 64, 1024):
            for margin in (Fraction(1, 4), Fraction(1), Fraction(3)):
                for variance in (Fraction(0), Fraction(1, 8)):
                    for width in (Fraction(0), Fraction(1), Fraction(8)):
                        expected = exact_sufficient(total, cohort, margin, variance, width)
                        observed = plan.sufficient(
                            total, cohort, np.asarray([float(margin)]),
                            np.asarray([float(variance)]), np.asarray([float(width)]), 15.2
                        )
                        assert observed == expected
                        helper_checks += 1
    zero_margin, zero_reason = plan.planning_count(
        "pooled", np.asarray([0.0]), np.asarray([0.0]), np.asarray([1.0]), 15.2, 2 ** 40
    )
    assert zero_margin is None and zero_reason == "grid_penalty_meets_or_exceeds_pilot_margin"
    cap_count, cap_reason = plan.planning_count(
        "pooled", np.asarray([0.25]), np.asarray([0.0]), np.asarray([1.0]), 1.0, 14
    )
    assert cap_count is None and cap_reason == "predeclared_search_cap"
    assert 0.25 - 7 / (3 * (12 - 1)) > 0
    return {
        "quantile_boundary_cases": len(fixtures),
        "exact_CDF_fallbacks_exercised": fallback_count,
        "sufficient_vs_exact_cases": helper_checks,
        "zero_margin_rejected": True,
        "non_power_of_two_cap_contract_gap": {
            "test_cap": 14, "feasible_even_count": 12, "helper_reported": cap_reason,
            "current_protocol_cap_is_power_of_two": True, "affects_run1": False,
        },
        "scientific_pipeline_called": False,
    }


def verify(source_root, output):
    assert identity(output / "RESULT.public.json")["sha256"] == EXPECTED_RESULT_SHA256
    result = json.loads((output / "RESULT.public.json").read_text())
    freeze = json.loads((output / "SOURCE_FREEZE.json").read_text())
    protocol = json.loads((source_root / "PROTOCOL.json").read_text())
    snapshot = json.loads(gzip.decompress((output / "SOURCE_SNAPSHOT.json.gz").read_bytes()))
    for name, expected in freeze["source_pins"].items():
        assert identity(source_root / name) == expected
        assert snapshot[name].encode() == (source_root / name).read_bytes()
    assert identity(output / "SOURCE_FREEZE.json") == result["source_freeze"]
    assert identity(output / "PILOT_MOMENTS.public.npz") == result["aggregate_moments"]
    assert identity(output / "PILOT_FIXED_ETAS.public.json") == result["fixed_thresholds"]
    assert result["completed"] and result["planning_only"] and not result["current_population_qualification"]
    assert result["family_size"] == 98376
    assert Fraction(result["family_alpha"]) / result["family_size"] == Fraction(result["per_coordinate_failure"])
    with np.load(output / "PILOT_MOMENTS.public.npz", allow_pickle=False) as archive:
        arrays = {name: archive[name] for name in archive.files}
    assert set(arrays) == {"eta_grid", "risk_mean", "risk_variance", "width", "mean_calls"}
    grid = arrays["eta_grid"]
    assert np.array_equal(grid, np.arange(-1024, 3073, dtype=np.float64) / 1024)
    for name, values in arrays.items():
        assert values.dtype == np.float64 and np.isfinite(values).all()
    for name in ("risk_mean", "risk_variance", "width"):
        assert arrays[name].shape == (24, 4097)
    assert arrays["mean_calls"].shape == (24, 4)
    assert np.all(arrays["risk_variance"] >= 0) and np.all(arrays["width"] >= 0)
    assert result["pilot_cohort_sizes"] == {"pooled": 512, "iid": 256, "ood": 256}
    thresholds = {
        (entry["cohort"], entry["law"], entry["label"]): Fraction(entry["eta"])
        for entry in result["thresholds"]
    }
    threshold_file = json.loads((output / "PILOT_FIXED_ETAS.public.json").read_text())
    assert threshold_file["thresholds"] == result["thresholds"] and len(thresholds) == 12
    for group_index, group in enumerate(result["group_order"]):
        threshold = thresholds[group["cohort"], group["law"], group["label"]]
        assert -1 <= threshold <= 3
        assert np.array_equal(arrays["width"][group_index], 20 * (6 - grid - float(threshold)))
    assert len(result["plans"]) == 144
    count_checks = 0
    exact_point_checks = 0
    smallest_positive_residual = float("inf")
    for row in result["plans"]:
        group_index = row["group_index"]
        group = result["group_order"][group_index]
        assert all(row[key] == group[key] for key in ("cohort", "law", "label", "parent"))
        denominator = row["grid_denominator"]
        assert denominator in (256, 1024)
        positions = np.arange(0, 4097, 1024 // denominator)
        effect = row["effect_fraction"]
        margins = arrays["risk_mean"][group_index, positions] - (1 - effect) * row["pilot_CVaR_difference"] - 1 / denominator
        variances = arrays["risk_variance"][group_index, positions]
        widths = arrays["width"][group_index, positions]
        total = row["risk_total_N"]
        assert isinstance(total, int) and total % 2 == 0 and total > 4
        current = residual(total, group["cohort"], margins, variances, widths, 15.2)
        previous = residual(total - 2, group["cohort"], margins, variances, widths, 15.2)
        assert np.all(current > 0) and np.any(previous <= 0)
        smallest_positive_residual = min(smallest_positive_residual, float(current.min()))
        count_checks += 1
        for checked_total, position, expected in (
            (total, int(positions[np.argmin(current)]), True),
            (total - 2, int(positions[np.argmin(previous)]), False),
        ):
            exact_margin = (
                Fraction(float(arrays["risk_mean"][group_index, position]))
                - (1 - Fraction(effect)) * Fraction(row["pilot_CVaR_difference"])
                - Fraction(1, denominator)
            )
            exact_width = 20 * (
                6 - Fraction(float(grid[position])) - thresholds[group["cohort"], group["law"], group["label"]]
            )
            assert exact_sufficient(
                checked_total, group["cohort"], exact_margin,
                Fraction(float(arrays["risk_variance"][group_index, position])), exact_width
            ) == expected
            exact_point_checks += 1
        for column, name, width in ((0, "mean", 8), (2, "calls", 12)):
            margin = effect * arrays["mean_calls"][group_index, column]
            variance = arrays["mean_calls"][group_index, column + 1]
            total = row[name + "_total_N"]
            assert total % 2 == 0 and total > 4
            assert residual(total, group["cohort"], margin, variance, width, 15.2) > 0
            assert residual(total - 2, group["cohort"], margin, variance, width, 15.2) <= 0
            count_checks += 1
        assert row["joint_total_N"] == max(row["risk_total_N"], row["mean_total_N"], row["calls_total_N"])
        joint_total = row["joint_total_N"]
        risk_lower = float(residual(joint_total, group["cohort"], margins, variances, widths, 15.2).min())
        mean_lower = float(residual(joint_total, group["cohort"], effect * arrays["mean_calls"][group_index, 0], arrays["mean_calls"][group_index, 1], 8, 15.2))
        calls_lower = float(residual(joint_total, group["cohort"], effect * arrays["mean_calls"][group_index, 2], arrays["mean_calls"][group_index, 3], 12, 15.2))
        assert min(risk_lower, mean_lower, calls_lower) > 0
        assert mean_lower + risk_lower / 4 + calls_lower / 100 > 0
    for scenario in result["scenarios"]:
        selected = [
            row for row in result["plans"]
            if row["effect_fraction"] == scenario["effect_fraction"] and
            (scenario["grid_selection"] == "either_predeclared_grid" or row["grid_denominator"] == scenario["grid_selection"])
        ]
        group_counts = [
            min(row["joint_total_N"] for row in selected if row["group_index"] == group_index)
            for group_index in range(24)
        ]
        total = max(group_counts)
        assert total == scenario["future_total_N"] and total // 2 == scenario["future_per_stratum_N"]
        assert [index for index, value in enumerate(group_counts) if value == total] == scenario["limiting_group_indices"]
        assert max(row[name] for row in selected for name in ("mean_total_N", "calls_total_N")) == scenario["full_family_mean_calls_only_N"]
        assert result["old_pipeline_CPU_seconds"] * total / 512 / 3600 == scenario["old_15_label_pipeline_linear_CPU_hours"]
    plan = import_plan(source_root)
    adversarial = adversarial_helpers(plan)
    for name, expected in freeze["source_pins"].items():
        assert identity(source_root / name) == expected
    return {
        "schema": "independent-tail-risk-implementation-review-v1",
        "completed": True,
        "source_pins": freeze["source_pins"],
        "result": identity(output / "RESULT.public.json"),
        "aggregate_moments": identity(output / "PILOT_MOMENTS.public.npz"),
        "source_snapshot_byte_equality": True,
        "plan_rows_checked": 144,
        "component_minimum_even_count_checks": count_checks,
        "exact_rational_bottleneck_and_predecessor_checks": exact_point_checks,
        "exact_point_scope": "Saved binary64 moments treated as exact values, exact frozen thresholds/log/grid; not a rederivation of true pilot moments",
        "all_numerical_joint_J_closures_checked": True,
        "smallest_positive_current_risk_residual": smallest_positive_residual,
        "scenarios": result["scenarios"],
        "limiting_group": result["group_order"][13],
        "adversarial_helpers": adversarial,
        "original_full_pipeline_executed": False,
        "scientific_PMFS_read_or_generated": 0,
        "new_worlds": 0, "new_Actor_calls": 0, "new_fits": 0,
        "population_or_power_qualification": False,
        "limitation": "Actual pilot matrices accepted as pinned aggregates; original ten exact moment checks not reexecuted",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    started = time.process_time()
    try:
        result = verify(arguments.source, arguments.output)
    except Exception as error:
        result = {"completed": False, "failure": {"type": type(error).__name__, "message": str(error)}}
    result["CPU_seconds"] = time.process_time() - started
    result["review_source"] = identity(Path(__file__))
    print(json.dumps(result, sort_keys=True, indent=2))
    if not result["completed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

