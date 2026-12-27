"""Conservative design calculations, not inferred Hepta population performance."""

import json
import math
from pathlib import Path


def design(delta, look, candidates, beta, gain_range, net_gap):
    if not (0 < delta < 1 and 0 < beta < 1):
        raise ValueError("probabilities must be strictly between zero and one")
    if look < 1 or candidates < 1 or gain_range <= 0 or net_gap <= 0:
        raise ValueError("positive look, candidate count, bound and gap required")
    alpha = delta / (look * (look + 1) * candidates)
    acceptance_radius = math.sqrt(math.log(2 / alpha))
    lower_tail_radius = math.sqrt(math.log(1 / beta))
    samples = math.ceil(
        2 * gain_range**2 * (acceptance_radius + lower_tail_radius)**2 / net_gap**2
    )
    return {
        "lifetime_delta": delta,
        "look": look,
        "frozen_candidates": candidates,
        "candidate_alpha": alpha,
        "failure_to_accept_target_beta": beta,
        "gain_absolute_bound": gain_range,
        "assumed_true_net_gap_above_threshold": net_gap,
        "sufficient_fresh_iid_clusters": samples,
        "acceptance_radius": gain_range * math.sqrt(2 * math.log(2 / alpha) / samples),
        "lower_mean_tail_radius": gain_range * math.sqrt(2 * math.log(1 / beta) / samples),
    }


def retention(alpha, maximum_failure_probability):
    if not (0 < alpha < 1 and 0 < maximum_failure_probability < 1):
        raise ValueError("probabilities must be strictly between zero and one")
    samples = math.ceil(math.log(alpha) / math.log1p(-maximum_failure_probability))
    return {
        "allocated_alpha": alpha,
        "maximum_failure_probability": maximum_failure_probability,
        "iid_clusters_with_zero_failures_required": samples,
        "upper_bound_at_that_n": -math.expm1(math.log(alpha) / samples),
    }


def result():
    return {
        "profile": "hepta.prospective-validation.design-illustration.v1",
        "scope": "Hypothetical iid bounded cluster design, not actual new observations or a claim about V1-V4.",
        "all_costs_and_nonnegative_transition_cost_must_be_known_or_separately_bounded": True,
        "guarantee_requires_declared_true_mean_gap_and_all_sampling_assumptions": True,
        "gain_designs": [
            design(.05, look, candidates, .2, 1, gap)
            for look in [1, 10, 100]
            for candidates in [1, 4]
            for gap in [.05, .1, .2]
        ],
        "zero_failure_designs": [
            retention(alpha, epsilon)
            for alpha in [.05, .00625]
            for epsilon in [.1, .01, .001]
        ],
        "unknown_cost_is_not_zero": True,
        "observed_extrema_do_not_establish_a_gain_bound": True,
        "repeated_queries_or_translations_are_not_additional_independent_clusters": True,
        "multiple_endpoints_require_separate_risk_allocation": True,
    }


if __name__ == "__main__":
    path = Path(__file__).with_suffix(".json")
    value = result()
    path.write_text(json.dumps(value, indent=2) + "\n")
    print(json.dumps({"path": str(path), "gain_designs": len(value["gain_designs"]),
                      "retention_designs": len(value["zero_failure_designs"])}))
