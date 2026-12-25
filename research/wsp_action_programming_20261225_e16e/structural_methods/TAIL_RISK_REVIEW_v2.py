import argparse
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import resource
import sys
import time

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy


def identity(payload):
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def exact_positive(total, cohort, margin, variance, width, logarithm):
    count = total if cohort == "pooled" else total // 2
    remaining = margin - 7 * width * logarithm / (3 * (count - 1))
    return remaining > 0 and remaining ** 2 > 2 * variance * logarithm / count


def residual(total, cohort, margin, variance, width, logarithm):
    count = total if cohort == "pooled" else total // 2
    return margin - numpy.sqrt(2 * variance * logarithm / count) - 7 * width * logarithm / (3 * (count - 1))


def cap_checks(source):
    specification = importlib.util.spec_from_file_location("independent_tail_v2_numerics", source)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    fixtures = ((Fraction(1, 4), Fraction(), Fraction(1)),
                (Fraction(1, 4), Fraction(), Fraction(3, 4)),
                (Fraction(1, 4), Fraction(1, 8), Fraction()),
                (Fraction(1, 2), Fraction(), Fraction()),
                (Fraction(1, 8), Fraction(1, 64), Fraction(1, 16)),
                (Fraction(), Fraction(), Fraction()))
    cases = 0
    for cohort in ("pooled", "iid", "ood"):
        for margin, variance, width in fixtures:
            for cap in range(43):
                expected = next((total for total in range(4, cap + 1, 2)
                                 if exact_positive(total, cohort, margin, variance, width, Fraction(1))), None)
                actual, reason = module.planning_count(cohort, float(margin), float(variance), float(width), 1.0, cap)
                assert actual == expected and (reason is None) == (expected is not None)
                cases += 1
    assert module.planning_count("pooled", 0.25, 0.0, 1.0, 1.0, 14) == (12, None)
    assert module.planning_count("pooled", 0.25, 0.0, 1.0, 1.0, 13) == (12, None)
    assert module.planning_count("pooled", 0.25, 0.0, 0.75, 1.0, 8)[0] is None
    rejected = 0
    for arguments in (("wrong", 1.0, 0.0, 1.0, 1.0, 14),
                      ("pooled", 1.0, -1.0, 1.0, 1.0, 14),
                      ("pooled", 1.0, 0.0, -1.0, 1.0, 14),
                      ("pooled", 1.0, 0.0, 1.0, 0.0, 14),
                      ("pooled", math.nan, 0.0, 1.0, 1.0, 14)):
        try:
            module.planning_count(*arguments)
        except ValueError:
            rejected += 1
    assert rejected == 5
    return {"exact_even_cap_cases": cases, "invalid_inputs_rejected": rejected,
            "cap14_and_cap13_minimum": 12, "strict_equality_boundary_rejected": True,
            "minimum_total_scope": 4, "original_full_run_or_finite_tests_called": False}


def run(options):
    result_raw = (options.source / "run1/RESULT.public.json").read_bytes()
    assert identity(result_raw)["sha256"] == "8356d39685061e7aaa1ad63d879ce954c954d22a4bf9b13f5472094fd76230e2"
    result = json.loads(result_raw)
    protocol = json.loads((options.source / "PROTOCOL.json").read_bytes())
    freeze_raw = (options.source / "run1/SOURCE_FREEZE.json").read_bytes()
    assert identity(freeze_raw) == result["source_freeze"]
    freeze = json.loads(freeze_raw)
    snapshot = json.loads(gzip.decompress((options.source / "run1/SOURCE_SNAPSHOT.json.gz").read_bytes()))
    source_bytes = {name: (options.source / name).read_bytes() for name in freeze["source_pins"]}
    assert all(identity(payload) == freeze["source_pins"][name] and payload == snapshot[name].encode()
               for name, payload in source_bytes.items())
    seal_raw = (options.v1 / "V1_SEAL.public.json").read_bytes()
    assert identity(seal_raw) == protocol["v1_seal"]
    seal = json.loads(seal_raw)
    sealed = {name: (options.v1 / name).read_bytes() for name in seal["files"]}
    assert all(identity(payload) == seal["files"][name] for name, payload in sealed.items())
    previous = json.loads(sealed["run1/RESULT.public.json"])
    support_raw = options.support_review.read_bytes()
    support = json.loads(support_raw)
    assert support["completed"] and protocol["support_result"] == support["all_source_pins_before_checks"]["audit/RESULT.public.json"]
    upper_losses = {name: Fraction(record["loss_upper"]) for name, record in support["domains"].items()}
    upper_losses["pooled"] = max(upper_losses.values())
    assert all(Fraction(result["bounds"][name]["loss_upper"]) == value for name, value in upper_losses.items())
    assert result["completed"] and result["planning_only"] and not result["current_population_qualification"]
    assert result["family_size"] == 98376 and result["group_order"] == previous["group_order"]
    assert result["thresholds"] == previous["thresholds"] and len(result["plans"]) == 144
    with numpy.load(io.BytesIO(sealed["run1/PILOT_MOMENTS.public.npz"]), allow_pickle=False) as archive:
        arrays = {name: archive[name] for name in archive.files}
    widths_raw = (options.source / "run1/RANGE_WIDTHS.public.npz").read_bytes()
    assert identity(widths_raw) == result["range_widths"]
    with numpy.load(io.BytesIO(widths_raw), allow_pickle=False) as archive:
        widths = archive["risk_width"]
        mean_widths = archive["paired_mean_width"]
    assert widths.shape == (24, 4097) and mean_widths.shape == (24,)
    thresholds = {(row["cohort"], row["law"], row["label"]): Fraction(row["eta"]) for row in result["thresholds"]}
    upward_checks = 0
    maximum_upward_excess = Fraction()
    exact_cache = {}
    for group_index, group in enumerate(result["group_order"]):
        group_key = tuple(group[name] for name in ("cohort", "law", "label"))
        upper, candidate_eta = upper_losses[group["cohort"]], thresholds[group_key]
        if group_key not in exact_cache:
            exact_cache[group_key] = [20 * (max(upper - Fraction(position - 1024, 1024), 0) + max(upper - candidate_eta, 0)) for position in range(4097)]
        for position, exact_width in enumerate(exact_cache[group_key]):
            value = float(widths[group_index, position])
            assert Fraction(value) >= exact_width and Fraction(math.nextafter(value, -math.inf)) < exact_width
            maximum_upward_excess = max(maximum_upward_excess, Fraction(value) - exact_width)
            upward_checks += 1
        value = float(mean_widths[group_index])
        assert Fraction(value) >= 2 * (upper + 1) and Fraction(math.nextafter(value, -math.inf)) < 2 * (upper + 1)
    assert numpy.all(widths <= arrays["width"]) and numpy.all(mean_widths <= 8)
    logarithm = Fraction(protocol["log_upper"])
    floating_logarithm = float(logarithm)
    exact_checks = component_checks = 0
    lowest_positive_margin = math.inf
    for plan in result["plans"]:
        group_index, cohort = plan["group_index"], plan["cohort"]
        positions = numpy.arange(0, 4097, 1024 // plan["grid_denominator"])
        effect = Fraction(plan["effect_fraction"])
        spacing = Fraction(1, plan["grid_denominator"])
        margins = arrays["risk_mean"][group_index, positions] - (1 - float(effect)) * plan["pilot_CVaR_difference"] - float(spacing)
        variances, risk_widths = arrays["risk_variance"][group_index, positions], widths[group_index, positions]
        count = plan["risk_total_N"]
        current = residual(count, cohort, margins, variances, risk_widths, floating_logarithm)
        predecessor = residual(count - 2, cohort, margins, variances, risk_widths, floating_logarithm)
        assert current.min() > 0 and predecessor.min() <= 0 and count % 2 == 0
        assert int(positions[numpy.argmin(current)]) == plan["risk_bottleneck_grid_index"]
        lowest_positive_margin = min(lowest_positive_margin, float(current.min()))
        for total, residuals, expected in ((count, current, True), (count - 2, predecessor, False)):
            position = int(positions[numpy.argmin(residuals)])
            exact_margin = Fraction(float(arrays["risk_mean"][group_index, position])) - (1 - effect) * Fraction(plan["pilot_CVaR_difference"]) - spacing
            assert exact_positive(total, cohort, exact_margin, Fraction(float(arrays["risk_variance"][group_index, position])), Fraction(float(widths[group_index, position])), logarithm) == expected
            exact_checks += 1
        component_checks += 1
        for offset, count_key, width in ((0, "mean_total_N", mean_widths[group_index]), (2, "calls_total_N", 12.0)):
            margin = effect * Fraction(float(arrays["mean_calls"][group_index, offset]))
            variance = Fraction(float(arrays["mean_calls"][group_index, offset + 1]))
            count = plan[count_key]
            assert count % 2 == 0 and exact_positive(count, cohort, margin, variance, Fraction(float(width)), logarithm)
            assert not exact_positive(count - 2, cohort, margin, variance, Fraction(float(width)), logarithm)
            exact_checks += 2
            component_checks += 1
        assert plan["joint_total_N"] == max(plan[name] for name in ("risk_total_N", "mean_total_N", "calls_total_N"))
        joint_risk = residual(plan["joint_total_N"], cohort, margins, variances, risk_widths, floating_logarithm).min()
        joint_mean = residual(plan["joint_total_N"], cohort, float(effect) * arrays["mean_calls"][group_index, 0], arrays["mean_calls"][group_index, 1], mean_widths[group_index], floating_logarithm)
        joint_calls = residual(plan["joint_total_N"], cohort, float(effect) * arrays["mean_calls"][group_index, 2], arrays["mean_calls"][group_index, 3], 12.0, floating_logarithm)
        assert min(joint_mean, joint_risk, joint_calls) > 0 and joint_mean + joint_risk / 4 + joint_calls / 100 > 0
    for scenario in result["scenarios"]:
        selected = [plan for plan in result["plans"] if plan["effect_fraction"] == scenario["effect_fraction"] and (scenario["grid_selection"] == "either_predeclared_grid" or plan["grid_denominator"] == scenario["grid_selection"])]
        minima = [min(plan["joint_total_N"] for plan in selected if plan["group_index"] == group_index) for group_index in range(24)]
        total = max(minima)
        assert total == scenario["future_total_N"] and total // 2 == scenario["future_per_stratum_N"]
        assert [index for index, value in enumerate(minima) if value == total] == scenario["limiting_group_indices"]
        assert max(plan[key] for plan in selected for key in ("mean_total_N", "calls_total_N")) == scenario["full_family_mean_calls_only_N"]
        expected_hours = Fraction(previous["old_pipeline_CPU_seconds"]) * total / 512 / 3600
        assert abs(Fraction(scenario["old_15_label_pipeline_linear_CPU_hours"]) - expected_hours) < Fraction(1, 1 << 40)
    finite_tests = cap_checks(options.source / "numerics.py")
    assert all((options.source / name).read_bytes() == payload for name, payload in source_bytes.items())
    assert all((options.v1 / name).read_bytes() == payload for name, payload in sealed.items())
    return {"completed": True, "source_pins": freeze["source_pins"], "result": identity(result_raw),
            "review_source": identity(Path(__file__).read_bytes()), "support_review": identity(support_raw),
            "v1_files_unchanged": len(sealed), "source_snapshot_byte_equality": True,
            "range_widths": identity(widths_raw), "risk_widths_checked_exactly": upward_checks,
            "mean_widths_checked_exactly": 24, "largest_upward_width_excess": str(maximum_upward_excess),
            "plan_rows_checked": 144, "component_minimum_even_count_checks": component_checks,
            "exact_rational_current_and_predecessor_checks": exact_checks,
            "lowest_positive_current_risk_residual": lowest_positive_margin, "finite_cap_checks": finite_tests,
            "all_J_lower_closures_checked": True, "scenarios": result["scenarios"],
            "new_worlds": 0, "Actor_calls": 0, "raw_PMFS_read_or_generated": 0, "fits": 0,
            "original_science_or_planning_pipeline_executed": False, "population_or_power_qualification": False,
            "exact_scope": "Saved binary64 pilot moments and scenario shifts treated as exact inputs; not true-moment interval qualification",
            "limitation": "Only supplied aggregates are independently checked; original full-PMF moment calculations are not rerun"}


def main():
    parser = argparse.ArgumentParser()
    for option in ("source", "v1", "support-review"):
        parser.add_argument("--" + option, type=Path, required=True)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (15, 18))
    started_cpu = time.process_time()
    try:
        result = run(options)
    except Exception as error:
        result = {"completed": False, "error_type": type(error).__name__, "error": str(error)}
    result["CPU_seconds"] = time.process_time() - started_cpu
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
