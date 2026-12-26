import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import resource
import time


def identity(path):
    payload = path.read_bytes()
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def hinge_value(measure, threshold):
    return threshold + 20 * sum(
        (probability * max(loss - threshold, Fraction()) for loss, probability in measure),
        Fraction(),
    )


def exact_tail_mean(measure):
    remaining_mass = Fraction(1, 20)
    total_loss = Fraction()
    for loss, probability in sorted(measure, reverse=True):
        taken_mass = min(remaining_mass, probability)
        total_loss += loss * taken_mass
        remaining_mass -= taken_mass
    assert remaining_mass == 0
    return 20 * total_loss


def lower_quantile(measure):
    cumulative_mass = Fraction()
    for loss, probability in sorted(measure):
        cumulative_mass += probability
        if cumulative_mass >= Fraction(19, 20):
            return loss
    raise AssertionError("MEASURE_MASS_INVALID")


def exact_grid(denominator):
    return tuple(Fraction(index, denominator) for index in range(-denominator, 3 * denominator + 1))


def run_checks(protocol):
    assert protocol["loss_support"] == [-1, 3]
    assert protocol["calls_support"] == [1, 7]
    assert Fraction(protocol["tail_probability"]) == Fraction(1, 20)
    measures = [
        ((Fraction(loss), Fraction(1)),) for loss in (-1, 0, Fraction(1, 3), 3)
    ]
    measures += [
        ((Fraction(-1), Fraction(40 - upper_mass, 40)), (Fraction(3), Fraction(upper_mass, 40)))
        for upper_mass in (1, 2, 3, 20, 39)
    ]
    measures.append(((Fraction(-1), Fraction(1, 4)), (Fraction(0), Fraction(7, 10)), (Fraction(2), Fraction(1, 20))))
    grid_checks = 0
    paired_sign_checks = 0
    for denominator in (4, 16):
        grid = exact_grid(denominator)
        step = Fraction(1, denominator)
        grid_values = []
        for measure in measures:
            assert sum((weight for loss, weight in measure), Fraction()) == 1
            risk = exact_tail_mean(measure)
            assert hinge_value(measure, lower_quantile(measure)) == risk
            grid_minimum = min(hinge_value(measure, threshold) for threshold in grid)
            assert risk <= grid_minimum <= risk + Fraction(19, 20) * step
            grid_values.append(grid_minimum)
            grid_checks += 1
        for parent_index, parent in enumerate(measures):
            for candidate in measures:
                for threshold in (lower_quantile(candidate), Fraction(3)):
                    proposed_lower = grid_values[parent_index] - hinge_value(candidate, threshold) - step
                    assert proposed_lower <= exact_tail_mean(parent) - exact_tail_mean(candidate)
                    paired_sign_checks += 1
    sharpness = []
    for denominator in protocol["parent_grid_denominators"]:
        step = Fraction(1, denominator)
        measure = ((step / 20, Fraction(1)),)
        grid_minimum = min(hinge_value(measure, threshold) for threshold in exact_grid(denominator))
        excess = grid_minimum - exact_tail_mean(measure)
        assert excess == Fraction(19, 20) * step
        sharpness.append({"denominator": denominator, "grid_minimum_excess": str(excess)})
    width_checks = 0
    for parent_threshold in (Fraction(-1), Fraction(0), Fraction(1, 2), Fraction(3)):
        for candidate_threshold in (Fraction(-1), Fraction(0), Fraction(1, 2), Fraction(3)):
            lower = parent_threshold - candidate_threshold - 20 * (3 - candidate_threshold)
            upper = parent_threshold - candidate_threshold + 20 * (3 - parent_threshold)
            assert upper - lower == 20 * (6 - parent_threshold - candidate_threshold)
            observations = []
            for parent_loss in (Fraction(-1), Fraction(3)):
                for candidate_loss in (Fraction(-1), Fraction(3)):
                    observation = hinge_value(((parent_loss, Fraction(1)),), parent_threshold) - hinge_value(((candidate_loss, Fraction(1)),), candidate_threshold)
                    assert lower <= observation <= upper
                    observations.append(observation)
                    width_checks += 1
            assert min(observations) == lower and max(observations) == upper
    parent = ((Fraction(0), Fraction(1)),)
    candidate = ((Fraction(1, 2), Fraction(1)),)
    invalid_fixed_parent_difference = hinge_value(parent, Fraction(1)) - hinge_value(candidate, Fraction(1, 2))
    true_difference = exact_tail_mean(parent) - exact_tail_mean(candidate)
    assert invalid_fixed_parent_difference == Fraction(1, 2) and true_difference == Fraction(-1, 2)
    mixture = ((Fraction(0), Fraction(1, 2)), (Fraction(2), Fraction(1, 2)))
    assert exact_tail_mean(mixture) == 2
    assert (exact_tail_mean(parent) + exact_tail_mean(((Fraction(2), Fraction(1)),))) / 2 == 1
    coarse_grid = set(exact_grid(256))
    fine_grid = set(exact_grid(1024))
    assert coarse_grid <= fine_grid
    family_size = 3 * 2 * 2 * 2 * (len(coarse_grid | fine_grid) + 2)
    assert family_size == protocol["future_family_size"] == 98376
    alpha = Fraction(protocol["family_alpha"])
    delta = alpha / family_size
    logarithm = Fraction(protocol["log_upper"])
    assert delta == Fraction(protocol["per_coordinate_failure"])
    exponential_lower = sum(
        (logarithm ** degree / math.factorial(degree) for degree in range(65)),
        Fraction(),
    )
    assert exponential_lower > 2 / delta
    observation_means = (Fraction(0), Fraction(1, 4), Fraction(3, 4), Fraction(1))
    observation_variances = (Fraction(0), Fraction(1, 16), Fraction(1, 16), Fraction(0))
    count = len(observation_means)
    average_mean = sum(observation_means) / count
    expected_sample_variance = sum(
        (observation_variances[first] + observation_variances[second] +
         (observation_means[first] - observation_means[second]) ** 2
         for first in range(count) for second in range(first + 1, count)), Fraction()
    ) / (count * (count - 1))
    expected_identity = sum(observation_variances) / count + sum(
        ((mean - average_mean) ** 2 for mean in observation_means), Fraction()
    ) / (count - 1)
    assert expected_sample_variance == expected_identity
    return {
        "completed": True,
        "grid_cases": grid_checks,
        "paired_lower_bound_cases": paired_sign_checks,
        "support_endpoint_cases": width_checks,
        "sharp_full_grid_examples": sharpness,
        "fixed_parent_threshold_counterexample": {
            "invalid_claim": str(invalid_fixed_parent_difference), "true_risk_improvement": str(true_difference)
        },
        "mixture_counterexample": {"mixture_CVaR": "2", "average_domain_CVaR": "1"},
        "grid_union_points": len(coarse_grid | fine_grid),
        "family_size": family_size,
        "per_coordinate_failure": str(delta),
        "log_upper": str(logarithm),
        "exponential_series_max_degree": 64,
        "exponential_series_lower_exceeds_target": True,
        "independent_nonidentical_expected_sample_variance_identity": str(expected_identity),
        "zero_width_endpoint_checked": True,
        "scientific_world_or_PMF_generation": False,
        "original_source_execution": False,
        "scope": "Finite exact-arithmetic mathematical fixtures only; no empirical confidence or power claim",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    arguments = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    started = time.process_time()
    try:
        result = run_checks(json.loads(arguments.protocol.read_text()))
    except Exception as error:
        result = {"completed": False, "failure": {"type": type(error).__name__, "message": str(error)}}
    result.update(
        protocol=identity(arguments.protocol), verifier=identity(Path(__file__)),
        CPU_seconds=time.process_time() - started,
    )
    print(json.dumps(result, sort_keys=True, indent=2))
    if not result["completed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

