"""Enumerate iid Bernoulli sample counts and check conditional step bounds."""

import argparse
import json
import math
import random
from dataclasses import asdict
from pathlib import Path

from direction_bounds import direction_interval, improvement_lower_bound


def bernoulli_case(p, eta, count):
    a = math.exp(-eta)
    moment = 1.0 - p + p * a
    true_ce = -math.log(moment) / eta
    tilted_p = p * a / moment
    true_gradient = (p - tilted_p) / eta
    h_bounds = ((p - 1.0) / eta, p / eta)
    outcomes = []
    for successes in range(count + 1):
        probability = (math.comb(count, successes) * p**successes
                       * (1.0 - p)**(count - successes))
        rewards = [1.0] * successes + [0.0] * (count - successes)
        interval = direction_interval(rewards, [(p - y) / eta for y in rewards],
                                      eta=eta, reward_bounds=(0.0, 1.0),
                                      direction_bounds=h_bounds)
        sample_moment = 1.0 - successes / count + successes / count * a
        ce_hat = -math.log(sample_moment) / eta
        covered = interval.lower - 1e-13 <= true_gradient <= interval.upper + 1e-13
        outcomes.append((probability, interval.estimate, ce_hat, covered))
    assert abs(math.fsum(row[0] for row in outcomes) - 1.0) < 2e-13
    coverage = math.fsum(row[0] for row in outcomes if row[3])
    gradient_bias = math.fsum(row[0] * row[1] for row in outcomes) - true_gradient
    gradient_bias_bound = min(1.0 / eta, (1.0 - a) / (4.0 * eta * a * a * count))
    ce_bias = math.fsum(row[0] * row[2] for row in outcomes) - true_ce
    ce_bias_bound = min(1.0, (1.0 - a)**2 / (8.0 * eta * a * a * count))
    assert coverage >= 0.95 - 1e-12
    assert abs(gradient_bias) <= gradient_bias_bound + 1e-12
    assert -1e-12 <= ce_bias <= ce_bias_bound + 1e-12
    return dict(p=p, eta=eta, samples=count, binomial_coverage_float=coverage,
                gradient_bias=gradient_bias, gradient_bias_absolute_bound=gradient_bias_bound,
                ce_bias=ce_bias, ce_upward_bias_bound=ce_bias_bound)


def positive_and_negative_checks():
    rng = random.Random(112358)
    rewards = [float(rng.getrandbits(1)) for _ in range(8192)]
    interval = direction_interval(rewards, [0.5 - y for y in rewards], eta=1.0,
                                  reward_bounds=(0.0, 1.0), direction_bounds=(-0.5, 0.5))
    assert interval.lower > 0.0
    curvature = 0.5  # A global bound for this logistic Bernoulli reference only.
    step = interval.lower / curvature
    gain_bound = improvement_lower_bound(interval, step=step, curvature_bound=curvature,
                                         admissible_step_bound=1.0)
    p_next = 1.0 / (1.0 + math.exp(-step))
    old_ce = -math.log(0.5 + 0.5 * math.exp(-1.0))
    new_ce = -math.log(1.0 - p_next + p_next * math.exp(-1.0))
    assert new_ce - old_ce >= gain_bound - 1e-13
    # Propagate both worse curvature and longer steps; neither may claim the same gain.
    worse_curvature = improvement_lower_bound(interval, step=step, curvature_bound=10.0,
                                              admissible_step_bound=1.0)
    assert worse_curvature < 0.0
    sparse = direction_interval([0.0, 1.0], [0.5, -0.5], eta=1.0,
                                reward_bounds=(0.0, 1.0), direction_bounds=(-0.5, 0.5))
    assert sparse.lower <= 0.0
    assert improvement_lower_bound(sparse, step=0.1, curvature_bound=curvature,
                                   admissible_step_bound=1.0) <= 0.0
    extreme = direction_interval([999.0, 1000.0], [0.1, -0.2], eta=1.0,
                                 reward_bounds=(0.0, 1000.0), direction_bounds=(-1.0, 1.0))
    assert extreme.vacuous and (extreme.lower, extreme.upper) == (-1.0, 1.0)
    assert math.isfinite(extreme.estimate)
    rejected = []
    invalid_calls = {
        "outside_support_segment": lambda: improvement_lower_bound(
            interval, step=0.2, curvature_bound=curvature, admissible_step_bound=0.1),
        "negative_curvature_bound": lambda: improvement_lower_bound(
            interval, step=0.1, curvature_bound=-1.0, admissible_step_bound=1.0),
        "unknown_curvature_bound": lambda: improvement_lower_bound(
            interval, step=0.1, curvature_bound=float("nan"), admissible_step_bound=1.0),
        "invalid_confidence": lambda: direction_interval(
            [0.0], [0.0], eta=1.0, reward_bounds=(0.0, 1.0),
            direction_bounds=(-1.0, 1.0), failure_probability=0.0),
        "violated_population_range": lambda: direction_interval(
            [2.0], [0.0], eta=1.0, reward_bounds=(0.0, 1.0),
            direction_bounds=(-1.0, 1.0)),
    }
    for name, call in invalid_calls.items():
        try:
            call()
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError(f"invalid case accepted: {name}")
    return dict(seed=112358, sample_count=len(rewards), success_count=int(sum(rewards)),
                interval=asdict(interval), known_reference_curvature=curvature, step=step,
                actual_reference_gain=new_ce - old_ce,
                gain_lower_on_coverage_event=gain_bound,
                worse_curvature_gain_lower=worse_curvature,
                sparse_interval=asdict(sparse), extreme_interval=asdict(extreme),
                expected_rejections=rejected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = [bernoulli_case(p, eta, n)
            for p in (0.25, 0.5, 0.75)
            for eta in (0.25, 1.0, 2.0)
            for n in (4, 16, 64, 256)]
    checks = positive_and_negative_checks()
    result = dict(
        scope="finite-law mathematical checks; no codec training, population generalization or outward-rounded bounds",
        configurations=len(rows), enumerated_counts=sum(row["samples"] + 1 for row in rows),
        minimum_coverage=min(row["binomial_coverage_float"] for row in rows),
        ratio_bias_bounds_pass=True, ce_bias_bounds_pass=True,
        cases=rows, independent_direction=checks,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(output=str(args.output), configurations=len(rows),
                          enumerated_counts=result["enumerated_counts"],
                          minimum_coverage=result["minimum_coverage"],
                          gradient_interval=[checks["interval"]["lower"], checks["interval"]["upper"]],
                          actual_reference_gain=checks["actual_reference_gain"],
                          conditional_gain_lower=checks["gain_lower_on_coverage_event"]), indent=2))


if __name__ == "__main__":
    main()
