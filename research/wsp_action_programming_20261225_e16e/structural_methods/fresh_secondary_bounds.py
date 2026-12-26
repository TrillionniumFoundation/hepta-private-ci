import argparse
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import sys
import time


WORLD_COUNT = 512
FAMILY_SIZE = 96
FAMILY_ALPHA = Fraction(1, 20)
LOG_UPPER = Fraction(83, 10)
DYADIC_SCALE = 1 << 80
LAWS = ("learned", "independent")
BASELINES = ("e6", "zero159")
CONTROLS = (*BASELINES, "exact_fixed_eta_teacher")
RANGE_WIDTHS = {"mean": 8, "calls": 12}
PROTOCOL_SHA256 = "cb10ed15dfca6256dae4dfa66985c95c5404a74f1f82cdb23feed8daddd7c36e"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(payload):
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def read_document(run_directory, relative_name, expected=None):
    relative_path = Path(relative_name)
    require(not relative_path.is_absolute() and ".." not in relative_path.parts, "Unsafe member path")
    resolved_path = (run_directory / relative_path).resolve(strict=True)
    require(resolved_path.is_relative_to(run_directory), "Member escapes the run directory")
    require(resolved_path.stat().st_size <= 4194304, "Input exceeds the frozen per-file limit")
    payload = resolved_path.read_bytes()
    observed_identity = identity(payload)
    if expected is not None:
        require(all(observed_identity[field] == expected[field] for field in ("bytes", "sha256")), "Member identity mismatch")
    decoded = gzip.decompress(payload) if relative_name.endswith(".gz") else payload
    return json.loads(decoded), observed_identity


def upward_root(value):
    require(value >= 0, "Negative square-root argument")
    scaled_floor = value.numerator * DYADIC_SCALE * DYADIC_SCALE // value.denominator
    upper = Fraction(math.isqrt(scaled_floor) + 1, DYADIC_SCALE)
    require(upper * upper >= value, "Square-root upper enclosure failed")
    require((upper - Fraction(1, DYADIC_SCALE)) ** 2 <= value, "Square-root enclosure is too wide")
    return upper


def scalar(value):
    return {"exact": str(value), "display": float(value)}


def primary_interval(saved):
    if "exact" in saved:
        exact = Fraction(saved["exact"])
        return exact, exact
    lower = Fraction.from_float(saved["lower"])
    upper = Fraction.from_float(saved["upper"])
    require(lower <= upper, "Invalid primary scalar interval")
    return lower, upper


def moments_from_integers(integer_sum, squared_sum, count, width, rounded_count):
    mean_lower = Fraction(integer_sum, count * DYADIC_SCALE)
    mean_upper = mean_lower + Fraction(rounded_count, count * DYADIC_SCALE)
    variance = Fraction(count * squared_sum - integer_sum * integer_sum,
                        count * (count - 1) * DYADIC_SCALE * DYADIC_SCALE)
    require(variance >= 0, "Negative exact sample variance")
    variance_upper = variance + Fraction(width, DYADIC_SCALE)
    return mean_lower, mean_upper, variance_upper


def verify_arithmetic():
    exponential_lower = sum((LOG_UPPER ** degree / math.factorial(degree) for degree in range(33)), Fraction())
    require(exponential_lower > 2 * FAMILY_SIZE / FAMILY_ALPHA, "Logarithm upper bound failed")
    examples = ((Fraction(-1, 3), Fraction(1, 7), Fraction(2, 5)),
                (Fraction(-4), Fraction(4), Fraction(0)),
                (Fraction(1, 3),) * 4)
    for values in examples:
        integers = [value.numerator * DYADIC_SCALE // value.denominator for value in values]
        rounded_count = sum(Fraction(integer, DYADIC_SCALE) != value for integer, value in zip(integers, values, strict=True))
        lower, upper, variance_upper = moments_from_integers(sum(integers), sum(integer ** 2 for integer in integers), len(values), 8, rounded_count)
        exact_mean = sum(values, Fraction()) / len(values)
        exact_variance = sum(((value - exact_mean) ** 2 for value in values), Fraction()) / (len(values) - 1)
        require(lower <= exact_mean <= upper and exact_variance <= variance_upper, "Dyadic moment enclosure failed")
        upward_root(variance_upper)
    return {"exact_logarithm_check": True, "finite_moment_enclosure_cases": len(examples),
            "log_argument": 3840, "positive_series_degree": 32}


def comparison_key(comparison):
    return tuple(comparison[field] for field in ("law", "baseline", "label", "metric"))


def analyze(run_directory):
    checks = verify_arithmetic()
    identities = {}
    completed, identities["RESULT.json"] = read_document(run_directory, "RESULT.json")
    require(completed["completed"] is True and completed["new_worlds"] == WORLD_COUNT, "Main run is not complete")
    require(completed["candidate_reselection"] is False and completed["new_gradient_steps"] == 0, "Main run scope changed")
    intent, identities["INTENT.json"] = read_document(run_directory, "INTENT.json")
    require(intent["protocol_identity"]["sha256"] == PROTOCOL_SHA256, "Unexpected primary protocol")
    require(intent["entropy_acquired"] is False, "Intent did not precede entropy")
    protocol = intent["protocol"]
    require(protocol["worlds"] == WORLD_COUNT and protocol["per_domain"] == 256, "Wrong sample allocation")
    require(protocol["domains"] == ["iid", "ood"] and protocol["laws"] == list(LAWS), "Wrong domain or law family")
    require(protocol["baselines"] == list(BASELINES), "Wrong baselines")
    require(protocol["parameter_family"]["controls"] == list(CONTROLS), "Wrong controls")
    require(protocol["parameter_family"]["selection_after_sampling"] is False, "Post-sampling family selection")
    require(Fraction(str(protocol["inference"]["family_alpha"])) == FAMILY_ALPHA, "Wrong family alpha")
    family_pin = completed["family"]
    family, identities[family_pin["file"]] = read_document(run_directory, family_pin["file"], family_pin)
    require(family["entropy_acquired"] is False and family["candidate_reselection_permitted"] is False, "Family was not frozen")
    require(family["history"] == protocol["historical_signatures"], "Historical exclusion identity changed")
    labels = sorted(family["parameters"])
    expected_labels = {f"{endpoint}__{kind}" for endpoint in protocol["parameter_family"]["raw_endpoints"] for kind in ("endpoint", "ray")}
    require(len(labels) == 12 and set(labels) == expected_labels, "Unexpected twelve-policy family")
    support, identities["GENERATOR_SUPPORT_BOUND.json"] = read_document(run_directory, "GENERATOR_SUPPORT_BOUND.json")
    require(support["maximum_reads"] == 3 and support["maximum_ticks"] == 6, "Generator horizon changed")
    require(support["source"] == protocol["original_source_identity"], "Generator source identity changed")
    for domain in protocol["domains"]:
        domain_bound = support["domains"][domain]
        require(domain_bound["payoff_range"] == [-3, 1] and domain_bound["calls_range"] == [1, 7], "Support ranges changed")
        require(Fraction(domain_bound["fee_bound_before_rounding"]) + Fraction(domain_bound["rounding_allowance"]) < 2, "Fee support bound failed")
    primary_pin = completed["statistics"]
    primary, identities[primary_pin["file"]] = read_document(run_directory, primary_pin["file"], primary_pin)
    require(primary["completed"] is True and primary["worlds"] == WORLD_COUNT, "Primary statistics are incomplete")
    inference = primary["inference"]
    require(inference["family_size"] == FAMILY_SIZE and Fraction(inference["family_alpha"]) == FAMILY_ALPHA, "Primary inference family changed")
    require(inference["hoeffding_log_upper"] == 8 and inference["candidate_reselection"] is False, "Primary inference contract changed")
    primary_comparisons = {comparison_key(comparison): comparison for comparison in inference["comparisons"]}
    specifications = [{"law": law, "baseline": baseline, "label": label, "metric": metric}
                      for law in LAWS for baseline in BASELINES for label in labels for metric in RANGE_WIDTHS]
    require(len(inference["comparisons"]) == FAMILY_SIZE and set(primary_comparisons) == {comparison_key(specification) for specification in specifications}, "Comparison keys differ")
    publics, identities["ALL_PUBLICS_BEFORE_GRAPHS.json"] = read_document(run_directory, "ALL_PUBLICS_BEFORE_GRAPHS.json")
    manifest, identities["ALL_PMFS.json"] = read_document(run_directory, "ALL_PMFS.json")
    require(len(publics) == WORLD_COUNT and manifest["complete"] is True and len(manifest["records"]) == WORLD_COUNT, "Incomplete fixed world set")
    require(len({public["name"] for public in publics}) == WORLD_COUNT, "Duplicate world names")
    require(Counter(public["split"] for public in publics) == {"iid": 256, "ood": 256}, "Incorrect stratum counts")
    integer_sums, squared_sums, rounded_counts = ([0] * FAMILY_SIZE for unused_axis in range(3))
    for public, pin in zip(publics, manifest["records"], strict=True):
        record, unused_identity = read_document(run_directory, pin["file"], pin)
        require(record["name"] == public["name"] and record["split"] == public["split"], "World identity or stratum mismatch")
        require(set(record["laws"]) == set(LAWS), "Unexpected saved laws")
        parsed = {}
        for law in LAWS:
            require(set(record["laws"][law]) == set(labels) | set(CONTROLS), "Saved policy labels differ")
            for label, saved in record["laws"][law].items():
                parsed[law, label, "mean"] = Fraction(saved["mean"])
                parsed[law, label, "calls"] = Fraction(saved["calls"])
                require(-3 <= parsed[law, label, "mean"] <= 1 and 1 <= parsed[law, label, "calls"] <= 7, "Saved summary exceeds declared support")
        for position, specification in enumerate(specifications):
            law, baseline, label, metric = comparison_key(specification)
            difference = parsed[law, label, metric] - parsed[law, baseline, metric]
            if metric == "calls":
                difference = -difference
            width = RANGE_WIDTHS[metric]
            require(Fraction(-width, 2) <= difference <= Fraction(width, 2), "Paired difference exceeds support")
            scaled_integer = difference.numerator * DYADIC_SCALE // difference.denominator
            integer_sums[position] += scaled_integer
            squared_sums[position] += scaled_integer * scaled_integer
            rounded_counts[position] += scaled_integer * difference.denominator != difference.numerator * DYADIC_SCALE
    comparisons = []
    for position, specification in enumerate(specifications):
        width = RANGE_WIDTHS[specification["metric"]]
        mean_lower, mean_upper, variance_upper = moments_from_integers(integer_sums[position], squared_sums[position], WORLD_COUNT, width, rounded_counts[position])
        square_root_upper = upward_root(2 * variance_upper * LOG_UPPER / WORLD_COUNT)
        linear_penalty = Fraction(7 * width, 3 * (WORLD_COUNT - 1)) * LOG_UPPER
        radius_upper = square_root_upper + linear_penalty
        lower_bound = mean_lower - radius_upper
        original = primary_comparisons[comparison_key(specification)]
        observed_lower, observed_upper = primary_interval(original["empirical"])
        require(mean_lower <= observed_upper and observed_lower <= mean_upper, "Observed mean is inconsistent with primary enclosure")
        primary_lower, primary_upper = primary_interval(original["hoeffding_lower"])
        primary_radius = Fraction(original["hoeffding_radius"]["exact"])
        require(primary_radius == width * upward_root(Fraction(8, 2 * WORLD_COUNT)), "Primary Hoeffding radius changed")
        require(mean_lower - primary_radius <= primary_upper and primary_lower <= mean_upper - primary_radius, "Primary Hoeffding enclosure is inconsistent")
        if mean_lower > primary_radius:
            require(original["simultaneous_positive"] is True, "Primary positive indicator mismatch")
        elif mean_upper <= primary_radius:
            require(original["simultaneous_positive"] is False, "Primary nonpositive indicator mismatch")
        comparisons.append(dict(specification, empirical_lower=scalar(mean_lower), empirical_upper=scalar(mean_upper),
            sample_variance_upper=scalar(variance_upper), bernstein_radius_upper=scalar(radius_upper),
            bernstein_lower=scalar(lower_bound), simultaneous_positive=lower_bound > 0,
            primary_hoeffding_lower_interval={"lower": scalar(primary_lower), "upper": scalar(primary_upper)},
            primary_hoeffding_radius=scalar(primary_radius), primary_simultaneous_positive=original["simultaneous_positive"],
            strictly_tighter_certified=lower_bound > primary_upper))
    grouped = []
    for metric in RANGE_WIDTHS:
        subset = [comparison for comparison in comparisons if comparison["metric"] == metric]
        lower_values = [Fraction(comparison["bernstein_lower"]["exact"]) for comparison in subset]
        radius_values = [Fraction(comparison["bernstein_radius_upper"]["exact"]) for comparison in subset]
        grouped.append({"metric": metric, "comparisons": len(subset),
            "secondary_positive_count": sum(comparison["simultaneous_positive"] for comparison in subset),
            "primary_positive_count": sum(comparison["primary_simultaneous_positive"] for comparison in subset),
            "strictly_tighter_count": sum(comparison["strictly_tighter_certified"] for comparison in subset),
            "best_secondary_lower": scalar(max(lower_values)),
            "radius_minimum": scalar(min(radius_values)), "radius_maximum": scalar(max(radius_values))})
    for relative_name, original_identity in identities.items():
        unused_document, current_identity = read_document(run_directory, relative_name, original_identity)
        require(current_identity == original_identity, "Run receipt changed during analysis")
    return {"schema": "fresh512-secondary-empirical-bernstein-result-v1", "completed": True,
        "analysis_label": "Secondary post-analysis; preregistered Hoeffding output preserved",
        "method": "Maurer-Pontil 2009 Theorem 11, independent nonidentical pooled observations",
        "primary_source_url": "https://arxiv.org/pdf/0907.3740", "primary_source_theorem": 11,
        "worlds": WORLD_COUNT, "strata": {"iid": 256, "ood": 256}, "family_size": FAMILY_SIZE,
        "family_alpha": str(FAMILY_ALPHA), "per_comparison_failure": str(FAMILY_ALPHA / FAMILY_SIZE),
        "log_upper": str(LOG_UPPER), "range_widths": RANGE_WIDTHS, "rounding_bits": 80,
        "target": protocol["domain_mixture"], "inputs": identities, "arithmetic_checks": checks,
        "original_run_CPU_seconds": completed["CPU_seconds"], "summary": grouped, "comparisons": comparisons,
        "total_positive_count": sum(comparison["simultaneous_positive"] for comparison in comparisons),
        "primary_total_positive_count": sum(comparison["primary_simultaneous_positive"] for comparison in comparisons),
        "strictly_tighter_count": sum(comparison["strictly_tighter_certified"] for comparison in comparisons),
        "saved_pmf_member_identities_verified": WORLD_COUNT, "per_world_values_emitted": False,
        "saved_payoff_distributions_recomputed": False, "primary_output_modified": False,
        "new_entropy": False, "candidate_reselection": False, "new_actor_or_teacher_calls": 0,
        "new_bootstrap_runs": 0, "population_CVaR_or_NDU_claim": False,
        "joint_primary_secondary_95_percent_coverage_claim": False}


def main():
    parser = argparse.ArgumentParser(description="Read a completed fixed fresh512 run and emit secondary paired mean/calls bounds to stdout.")
    parser.add_argument("--run", required=True, type=Path)
    arguments = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (18, 19))
    source_identity = identity(Path(__file__).read_bytes())
    try:
        result = analyze(arguments.run.resolve(strict=True))
    except Exception as error:
        result = {"completed": False, "error_type": type(error).__name__, "error": str(error),
                  "analysis_label": "Secondary analysis failure; primary results unchanged"}
    result["verifier_source"] = source_identity
    result["CPU_seconds"] = time.process_time()
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
