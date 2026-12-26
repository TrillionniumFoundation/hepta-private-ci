import argparse
from bisect import bisect_left
from fractions import Fraction
import gzip
import hashlib
import io
import itertools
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


def count_vector_sums(values, count):
    return {sum(amount * value for amount, value in zip(multiplicities, values, strict=True))
            for multiplicities in itertools.product(range(count + 1), repeat=len(values))
            if sum(multiplicities) == count}


def independent_alphabet(domain, uniform_duration=False):
    read_prices = [Fraction(str(value)) for value in domain["prices"]]
    repair_price = Fraction(str(domain["repair_price"]))
    latency_price = Fraction(str(domain["latency_price"]))
    latency_costs = [latency_price * Fraction(str(value)) for value in domain["durations"]]
    scale = math.lcm(*(value.denominator for value in read_prices + [repair_price] + latency_costs))
    read_units = [int(value * scale) for value in read_prices]
    latency_units = [int(value * scale) for value in latency_costs]
    repair_units = int(repair_price * scale)
    fee_units = set()
    count_cases = 0
    for continuing, reads, repairs in itertools.product(range(7), range(4), range(4)):
        if repairs > reads or reads + repairs > continuing:
            continue
        latency_sums = {continuing * value for value in latency_units} if uniform_duration else count_vector_sums(latency_units, continuing)
        for latency_sum, read_sum in itertools.product(latency_sums, count_vector_sums(read_units, reads)):
            fee_units.add(latency_sum + read_sum + repairs * repair_units)
        count_cases += 1
    fees = {Fraction(value, scale) for value in fee_units}
    losses = sorted({fee - payoff for fee in fees for payoff in (-1, 0, 1)})
    input_error = 3 * max(abs(Fraction(value) - Fraction(str(value))) for value in domain["prices"])
    input_error += 3 * abs(Fraction(domain["repair_price"]) - repair_price)
    input_error += 6 * max(abs(Fraction(domain["latency_price"]) * Fraction(duration) - latency_price * Fraction(str(duration))) for duration in domain["durations"])
    return fees, losses, input_error, count_cases, scale


def exact_positive(total, cohort, margin, variance, width, logarithm):
    count = total if cohort == "pooled" else total // 2
    remaining = margin - 7 * width * logarithm / (3 * (count - 1))
    return remaining > 0 and remaining ** 2 > 2 * variance * logarithm / count


def residual(total, cohort, margin, variance, width, logarithm):
    count = total if cohort == "pooled" else total // 2
    return margin - numpy.sqrt(2 * variance * logarithm / count) - 7 * width * logarithm / (3 * (count - 1))


def run(options):
    result_raw = (options.source / "run1/RESULT.public.json").read_bytes()
    assert identity(result_raw)["sha256"] == "b3d28db85d373d53584bbeb77cf541f68be38abd2d4d5b7a2581fd7eb8413b23"
    result = json.loads(result_raw)
    protocol = json.loads((options.source / "PROTOCOL.json").read_bytes())
    freeze_raw = (options.source / "run1/SOURCE_FREEZE.json").read_bytes()
    assert identity(freeze_raw) == result["source_freeze"]
    freeze = json.loads(freeze_raw)
    snapshot = json.loads(gzip.decompress((options.source / "run1/SOURCE_SNAPSHOT.json.gz").read_bytes()))
    source_paths = {name: options.source / name if not name.startswith(("v1/", "v2/")) else options.v1 / name[3:] if name.startswith("v1/") else options.v1 / name for name in freeze["source_pins"]}
    source_bytes = {name: path.read_bytes() for name, path in source_paths.items()}
    assert all(identity(payload) == freeze["source_pins"][name] and payload == snapshot[name].encode() for name, payload in source_bytes.items())
    generator_raw = options.generator_protocol.read_bytes()
    assert identity(generator_raw) == protocol["generator_protocol"] == freeze["input_protocol"]
    generator = json.loads(generator_raw)
    support_raw = options.support_review.read_bytes()
    support = json.loads(support_raw)
    assert support["completed"] and support["all_source_pins_before_checks"]["joint_protocol.json"] == identity(generator_raw)
    assert support["all_source_pins_before_checks"]["audit/RESULT.public.json"] == protocol["support_result"] == freeze["support_result"]
    envelope, penalty = Fraction(protocol["loss_envelope"]), Fraction(protocol["grid_penalty"])
    assert envelope == Fraction(1, 1 << 39) and penalty == 2 * envelope
    grid_raw = (options.source / "run1/SOURCE_GRIDS.public.json").read_bytes()
    assert identity(grid_raw) == result["source_grids"]
    grids = json.loads(grid_raw)
    losses, domain_records, upper_losses = {}, {}, {}
    for cohort, field in (("iid", "train_domain"), ("ood", "ood_domain")):
        fees, losses[cohort], input_error, count_cases, scale = independent_alphabet(generator[field])
        operation_error = Fraction(24, 1 << 52)
        assert input_error + operation_error < envelope
        assert input_error == Fraction(result["bounds"][cohort]["input_error"])
        assert len(fees) == result["bounds"][cohort]["fee_count"] and max(fees) == Fraction(result["bounds"][cohort]["maximum_nominal_fee"])
        upper_losses[cohort] = Fraction(support["domains"][cohort]["loss_upper"])
        domain_records[cohort] = {"fee_count": len(fees), "loss_count": len(losses[cohort]),
                                  "input_error": str(input_error), "operation_error": str(operation_error),
                                  "count_cases": count_cases, "integer_scale": scale}
    losses["pooled"] = sorted(set(losses["iid"]) | set(losses["ood"]))
    upper_losses["pooled"] = max(upper_losses.values())
    coverage_checks = 0
    largest_float_grid_error = Fraction()
    for cohort in ("iid", "ood", "pooled"):
        thresholds = [Fraction(value) for value in grids[cohort]["thresholds"]]
        assert thresholds == [value + envelope for value in losses[cohort]]
        assert list(map(Fraction, grids[cohort]["nominal_losses"])) == losses[cohort]
        assert len(thresholds) == result["grid_sizes"][cohort]
        for nominal_loss in losses[cohort]:
            for displacement in (-envelope, Fraction(), envelope):
                actual_loss = nominal_loss + displacement
                selected = thresholds[bisect_left(thresholds, actual_loss)]
                assert 0 <= selected - actual_loss <= penalty
                coverage_checks += 1
        largest_float_grid_error = max(largest_float_grid_error, *(abs(Fraction(float(value)) - value) for value in thresholds))
    for record in domain_records.values():
        assert Fraction(record["input_error"]) + Fraction(record["operation_error"]) + largest_float_grid_error < envelope
    family = 8 * sum(len(losses[cohort]) + 2 for cohort in losses)
    assert family == result["family_size"] == protocol["family_size"] == 12120
    failure = Fraction(protocol["family_alpha"]) / family
    assert failure == Fraction(protocol["per_coordinate_failure"])
    logarithm = Fraction(protocol["log_upper"])
    partial = sum((logarithm ** degree / math.factorial(degree) for degree in range(65)), Fraction())
    assert partial > 2 / failure
    bad_losses = independent_alphabet(generator["train_domain"], uniform_duration=True)[1]
    true_fee = Fraction()
    charge = 0.0
    for duration in (0.5, 0.5, 0.5, 0.25):
        following = charge + generator["train_domain"]["latency_price"] * duration
        true_fee += Fraction(following - charge)
        charge = following
    bad_grid = [value + envelope for value in bad_losses]
    bad_distance = bad_grid[bisect_left(bad_grid, true_fee)] - true_fee
    assert bad_distance > penalty and Fraction(7, 160) in losses["iid"] and Fraction(7, 160) not in bad_losses
    intersection = sorted(set(losses["iid"]) & set(losses["ood"]))
    assert len(intersection) < len(losses["pooled"])
    gap_loss = next(value for value in losses["pooled"] if value not in intersection and bisect_left(intersection, value) < len(intersection) and intersection[bisect_left(intersection, value)] - value > penalty)
    assert 19 * envelope > penalty
    counterexamples = {"uniform_duration_omits_mixed_fee": "7/160", "uniform_duration_true_F64_fee": str(true_fee),
                       "uniform_duration_uncovered_distance": str(bad_distance),
                       "pooled_intersection_loses_atom": str(gap_loss), "pooled_intersection_size": len(intersection),
                       "unshifted_nominal_under_only_envelope_assumption_CVaR_error": str(19 * envelope)}
    previous_raw = (options.v1 / "run1/RESULT.public.json").read_bytes()
    assert identity(previous_raw) == protocol["v1_result"]
    previous = json.loads(previous_raw)
    prior_moments_raw = (options.v1 / "run1/PILOT_MOMENTS.public.npz").read_bytes()
    assert identity(prior_moments_raw)["sha256"] == "d3ea359db4395c660a7da94b53a3d6240aba25a9bee2cf88409dbf38956ca012"
    with numpy.load(io.BytesIO(prior_moments_raw), allow_pickle=False) as archive:
        mean_calls = archive["mean_calls"]
    moments_raw = (options.source / "run1/PILOT_MOMENTS.public.npz").read_bytes()
    assert identity(moments_raw) == result["aggregate_moments"]
    with numpy.load(io.BytesIO(moments_raw), allow_pickle=False) as archive:
        arrays = {name: archive[name] for name in archive.files}
    assert set(arrays) == {str(index) + "_" + metric for index in range(24) for metric in ("risk_mean", "risk_variance", "width")}
    assert result["group_order"] == previous["group_order"] and result["thresholds"] == previous["thresholds"]
    candidates = {(row["cohort"], row["law"], row["label"]): Fraction(row["eta"]) for row in result["thresholds"]}
    width_checks = component_checks = exact_checks = 0
    for group_index, group in enumerate(result["group_order"]):
        candidate_eta = candidates[tuple(group[name] for name in ("cohort", "law", "label"))]
        grid = list(map(Fraction, grids[group["cohort"]]["thresholds"]))
        for position, threshold in enumerate(grid):
            exact_width = 20 * (max(upper_losses[group["cohort"]] - threshold, 0) + max(upper_losses[group["cohort"]] - candidate_eta, 0))
            saved_width = float(arrays[str(group_index) + "_width"][position])
            assert Fraction(saved_width) >= exact_width and Fraction(math.nextafter(saved_width, -math.inf)) < exact_width
            width_checks += 1
    for plan in result["plans"]:
        group_index, cohort = plan["group_index"], plan["cohort"]
        effect = Fraction(plan["effect_fraction"])
        risk_mean, risk_variance, widths = (arrays[str(group_index) + "_" + metric] for metric in ("risk_mean", "risk_variance", "width"))
        margins = risk_mean - (1 - float(effect)) * plan["pilot_CVaR_difference"] - float(penalty)
        count = plan["risk_total_N"]
        current = residual(count, cohort, margins, risk_variance, widths, float(logarithm))
        predecessor = residual(count - 2, cohort, margins, risk_variance, widths, float(logarithm))
        assert current.min() > 0 and predecessor.min() <= 0
        assert int(numpy.argmin(current)) == plan["risk_bottleneck_index"]
        for total, residuals, expected in ((count, current, True), (count - 2, predecessor, False)):
            position = int(numpy.argmin(residuals))
            margin = Fraction(float(risk_mean[position])) - (1 - effect) * Fraction(plan["pilot_CVaR_difference"]) - penalty
            assert exact_positive(total, cohort, margin, Fraction(float(risk_variance[position])), Fraction(float(widths[position])), logarithm) == expected
            exact_checks += 1
        component_checks += 1
        for offset, key, exact_width in ((0, "mean_total_N", 2 * (upper_losses[cohort] + 1)), (2, "calls_total_N", Fraction(12))):
            width = float(exact_width)
            if Fraction(width) < exact_width:
                width = math.nextafter(width, math.inf)
            margin = effect * Fraction(float(mean_calls[group_index, offset]))
            variance = Fraction(float(mean_calls[group_index, offset + 1]))
            assert exact_positive(plan[key], cohort, margin, variance, Fraction(width), logarithm)
            assert not exact_positive(plan[key] - 2, cohort, margin, variance, Fraction(width), logarithm)
            component_checks += 1
            exact_checks += 2
        assert plan["joint_total_N"] == max(plan[key] for key in ("risk_total_N", "mean_total_N", "calls_total_N"))
    for scenario in result["scenarios"]:
        selected = [plan for plan in result["plans"] if plan["effect_fraction"] == scenario["effect_fraction"]]
        total = max(plan["joint_total_N"] for plan in selected)
        assert total == scenario["future_total_N"] and total // 2 == scenario["future_per_stratum_N"]
        assert [plan["group_index"] for plan in selected if plan["joint_total_N"] == total] == scenario["limiting_group_indices"]
        assert max(plan[key] for plan in selected for key in ("mean_total_N", "calls_total_N")) == scenario["full_family_mean_calls_only_N"]
    assert all(path.read_bytes() == source_bytes[name] for name, path in source_paths.items())
    return {"completed": True, "result": identity(result_raw), "source_pins": freeze["source_pins"],
            "review_source": identity(Path(__file__).read_bytes()), "support_review": identity(support_raw),
            "grid_pin": identity(grid_raw), "aggregate_pin": identity(moments_raw), "v1_mean_calls_dependency": identity(prior_moments_raw),
            "domain_alphabets": domain_records, "grid_sizes": result["grid_sizes"], "family_size": family,
            "coverage_endpoint_checks": coverage_checks, "largest_grid_F64_rounding_error": str(largest_float_grid_error),
            "actual_source_error_plus_grid_rounding_below_envelope": True, "log_upper_exact_series_degree": 64,
            "counterexamples": counterexamples, "risk_width_checks": width_checks, "plan_rows_checked": len(result["plans"]),
            "component_minimum_count_checks": component_checks, "exact_current_predecessor_checks": exact_checks,
            "scenarios": result["scenarios"], "no_root_helpers_executed": True,
            "root_reported_atom_coverage_not_reexecuted": result["parsed_saved_atoms"],
            "root_exact_moment_checks_not_reexecuted": len(result["exact_moment_checks"]),
            "new_scientific_worlds": 0, "Actor_calls": 0, "PMFS_read_or_generated": 0, "rng_calls": 0,
            "population_or_power_qualification": False,
            "limitations": ["v3 omits mean/calls moments; frozen v1 aggregate is a required independent replay dependency",
                            "Floating pilot moments are planning inputs, not outward enclosures of true moments",
                            "Original 24 complete-cohort exact moment checks are read as reported evidence, not rerun"]}


def main():
    parser = argparse.ArgumentParser()
    for option in ("source", "v1", "generator-protocol", "support-review"):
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
