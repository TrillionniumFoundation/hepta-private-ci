"""Independent exact peer review of filtration and proper-risk claims.

No author checker, project source, neural package, random sampler or external
solver is imported. The particle example is recomputed by binomial counts,
rather than the author's ordered-pair enumeration.
"""

from fractions import Fraction as Q
import hashlib
import itertools
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def transform(x, instant, beta):
    assert x > 0 and instant >= 0 and beta > 0
    return 1 / (instant + beta / x)


def target_loss(p, q):
    # The excess-risk decomposition gives an independent computation.
    return (p - q) ** 2 + q * (1 - q)


def polynomial_from_three_values(function):
    zero, middle, one = (function(x) for x in (Q(0), Q(1, 2), Q(1)))
    quadratic = 2 * (one - 2 * middle + zero)
    linear = one - zero - quadratic
    return zero, linear, quadratic


def particle_law(q, scale, instant, beta, outer):
    conditional, term_count, terminal_values = [], 0, set()
    for ones in range(3):
        inverse = Q(0)
        for y in (0, 1):
            score = Q(int(ones != 1) - (ones if y else 2 - ones))
            payoff = scale / (3 + score)
            terminal_values.add(payoff)
            inverse += (q if y else 1 - q) / payoff
            term_count += math.comb(2, ones)
        conditional.append(transform(inverse, instant, beta))

    def continuation(p):
        return sum(
            math.comb(2, ones) * p**ones * (1 - p) ** (2 - ones) * conditional[ones]
            for ones in range(3)
        )

    coefficients = polynomial_from_three_values(continuation)
    constant, linear, quadratic = coefficients
    assert quadratic > 0
    best = -linear / (2 * quadratic)
    assert 0 < best < 1
    for j in range(21):
        p = Q(j, 20)
        assert continuation(p) == constant + linear * p + quadratic * p**2
        assert continuation(p) - continuation(best) == quadratic * (p - best) ** 2

    def final(p):
        value = continuation(p)
        return transform(value, instant, beta) if outer else value

    def flat(p):
        # E[delta-kernel U-stat] = -1 + 2 * Brier risk.
        return (2 + 2 * target_loss(p, q)) / scale

    return {
        "conditional": list(map(str, conditional)),
        "coefficients": list(map(str, coefficients)),
        "best": str(best),
        "truth_Q": str(continuation(q)),
        "best_Q": str(continuation(best)),
        "truth_W": str(final(q)),
        "best_W": str(final(best)),
        "W_improvement": str(final(q) - final(best)),
        "truth_flat": str(flat(q)),
        "best_flat": str(flat(best)),
        "flat_degradation": str(flat(best) - flat(q)),
        "terminal_bounds": list(map(str, (min(terminal_values), max(terminal_values)))),
        "ordered_target_events_represented": term_count,
        "binomial_target_events_used": 6,
        "grid_identities": 21,
    }


def main():
    pins = {
        "research/portfolio_control_v5/RECURSIVE_PROPERNESS_AND_CALIBRATION.zh-CN.md": "9006a7ceedb980662acb573c39c06bbc2c7efbfb73c608c6c9aa25f31c7bc384",
        "research/portfolio_control_v5/RECURSIVE_PROPERNESS_CURRENT_PROFILE_WITNESS.zh-CN.md": "8176ee73cef4077eca5e11a8bc4cf2fa6a149e88aad82fc9a1d1fcbf79aa97c9",
        "portfolio_math/verify_recursive_properness_v1.py": "ed22fd8a9eaa6cf25c4a07b21cc2cca35e6c95980569b67f039b6def85fe97b0",
        "portfolio_math/RECURSIVE_PROPERNESS_EXACT_CHECK_V1.json": "09d00a109763fb238f62e37813dab3de3ab112f4f0324f98f707706633e2a713",
        "portfolio_math/verify_recursive_properness_current_profile_v1.py": "09ae21efa4a6bab209c10680b03add14aedc71ec41e0b96587862ac885144e0d",
        "portfolio_math/RECURSIVE_PROPERNESS_CURRENT_PROFILE_EXACT_V1.json": "e7f624464c9552fb20e267b818bdd035eea4fc9112a4931649bb17b894dbba8d",
    }
    for name, expected in pins.items():
        assert digest(ROOT / name) == expected, name
    original = json.loads((ROOT / "portfolio_math/RECURSIVE_PROPERNESS_EXACT_CHECK_V1.json").read_bytes())
    current = json.loads((ROOT / "portfolio_math/RECURSIVE_PROPERNESS_CURRENT_PROFILE_EXACT_V1.json").read_bytes())

    sufficient = []
    candidates = [Q(j, 4) for j in range(5)]
    for q in (Q(1, 4), Q(1, 2), Q(3, 4)):
        values = []
        for p in candidates:
            risk = 1 + target_loss(p, q)
            child = transform(risk, Q(1), Q(1)) / 3 + 2 * transform(risk, Q(1, 2), Q(3, 4)) / 3
            values.append((transform(child, Q(1, 4), Q(3, 4)), p))
        ordered = sorted(values)
        assert ordered[0][1] == q and ordered[0][0] < ordered[1][0]
        sufficient.append({"q": str(q), "minimum_W": str(ordered[0][0])})
    assert sufficient == original["fixed_information_sufficient_examples"]["same_target_law_examples"]
    policies = []
    for reports in itertools.product(candidates, repeat=2):
        contributions = []
        for j, (p, q) in enumerate(zip(reports, (Q(1, 4), Q(3, 4)))):
            risk = 1 + target_loss(p, q)
            contributions.append(Q(j + 1, 3) * transform(risk, Q(j + 1, 2), Q(3, 4)))
        policies.append((transform(sum(contributions), Q(1, 4), Q(3, 4)), reports))
    ordered = sorted(policies)
    assert ordered[0][1] == (Q(1, 4), Q(3, 4)) and ordered[0][0] < ordered[1][0]
    assert str(ordered[0][0]) == original["fixed_information_sufficient_examples"]["independent_state_reports_minimum_W"]

    q = Q(3, 4)
    revealed = {}
    for p in (q, Q(7, 8)):
        # Write the transformed loss as 1 - 1/(2 + squared error).
        nested = 1 - q / (2 + (1 - p) ** 2) - (1 - q) / (2 + p**2)
        revealed[str(p)] = {"flat": str(1 + target_loss(p, q)), "nested": str(nested)}
    revealed_difference = Q(revealed[str(q)]["nested"]) - Q(revealed["7/8"]["nested"])
    derivative = 2 * q * (1 - q) * (1 / (2 + q**2) ** 2 - 1 / (2 + (1 - q) ** 2) ** 2)
    author = original["target_revelation_counterexample"]
    assert revealed[str(q)] == {"flat": author["flat_truth_W"], "nested": author["nested_truth_W"]}
    assert revealed["7/8"] == {"flat": author["flat_alternative_W"], "nested": author["nested_alternative_W"]}
    assert str(revealed_difference) == author["nested_truth_minus_alternative"]
    assert str(derivative) == author["nested_derivative_at_truth"] and derivative < 0

    particle = particle_law(q, Q(1), Q(1), Q(1), False)
    author = original["generated_particle_filtration_counterexample"]
    for ours, theirs in {
        "coefficients": "nested_polynomial_coefficients",
        "best": "strict_global_quadratic_optimum",
        "truth_W": "nested_W_at_truth",
        "best_W": "nested_W_at_global_optimum",
        "W_improvement": "nested_improvement",
        "truth_flat": "flat_proper_W_at_truth",
        "best_flat": "flat_proper_W_at_nested_optimum",
        "flat_degradation": "flat_proper_degradation",
    }.items():
        assert particle[ours] == author[theirs], (ours, theirs)
    same_profile = particle_law(q, Q(4), Q(1, 4), Q(3, 4), True)
    for ours, theirs in {
        "best": "unique_global_nested_optimum_p",
        "truth_Q": "truth_Q0",
        "best_Q": "optimum_Q0",
        "truth_W": "truth_W0",
        "best_W": "optimum_W0",
        "W_improvement": "nested_W_improvement",
        "truth_flat": "truth_flat_proper_inverse",
        "best_flat": "nested_optimum_flat_proper_inverse",
        "flat_degradation": "flat_proper_risk_degradation",
        "terminal_bounds": "terminal_G_exact_bounds",
    }.items():
        assert same_profile[ours] == current[theirs], (ours, theirs)

    tower_cases = 0
    for q2, p in itertools.product((Q(1, 4), Q(1, 2), Q(3, 4)), (Q(j, 8) for j in range(9))):
        weighted_outcomes = sum((q2 if y else 1 - q2) * (1 + (p - y) ** 2) * Q(8, 3) for y in (0, 1))
        assert weighted_outcomes == (1 + target_loss(p, q2)) * Q(8, 3)
        tower_cases += 1
    weighted = lambda p: Q(3, 2) * (1 + target_loss(p, Q(2, 3)))
    assert weighted(Q(1, 2)) == Q(15, 8) and weighted(Q(2, 3)) == Q(11, 6)
    assert weighted(Q(1, 2)) - weighted(Q(2, 3)) == Q(1, 24)

    grid = [Q(j, 20) for j in range(21)]
    feasible = [p for p in grid if 2 * (p - q) ** 2 <= Q(1, 200)]
    assert list(map(str, feasible)) == original["explicit_calibration_constraint"]["feasible_candidates"]
    assert [p for p in grid if 2 * (p - q) ** 2 <= 0] == [q]
    for p, baseline in itertools.product(grid, repeat=2):
        # The q-q constant cancels in a comparison; it does not become known.
        risk_difference = 2 * target_loss(p, q) - 2 * target_loss(baseline, q)
        assert risk_difference == 2 * (p - q) ** 2 - 2 * (baseline - q) ** 2

    report = {
        "schema": "hepta.recursive-properness-root-peer.v1",
        "status": "all_independent_exact_comparisons_passed",
        "root_checker_sha256": digest(Path(__file__)),
        "pinned_author_artifacts": pins,
        "same_information_report_candidates": 15,
        "independent_state_report_policies": 25,
        "target_revelation_values": revealed,
        "target_revelation_derivative_at_truth": str(derivative),
        "unrevealed_target_particle_nesting": particle,
        "same_bridge_constants_exact_nesting": same_profile,
        "fixed_beta_tower_identities": tower_cases,
        "target_weight_tilt_optimum": "2/3",
        "target_weight_tilt_W_improvement": "1/24",
        "relative_risk_vs_absolute_calibration_identities": len(grid) ** 2,
        "manual_mathematical_review": [
            "Pointwise conditional proper risk survives common increasing same-kernel backward recursion",
            "Strictness at a specified root requires positive conditional probability of a reachable strict event at that root",
            "Reports committed before new information cannot use a later statewise optimum as a feasible earlier report",
            "Intermediate generated particles change the conditional aggregation; independence from the external target is insufficient",
            "Constant or conditionally target-independent linear weights preserve properness; target-dependent weights tilt the law",
            "Relative proper-risk noninferiority yields absolute calibration only with a baseline or q-q reference certificate",
            "Finite fixed-candidate source-cluster Hoeffding gate requires the declared iid population and sampling law",
            "The gate is not a proof of a dynamic Bellman constraint, adaptive unlimited model selection or global neural optimality",
        ],
        "author_code_imports": 0,
        "Torch_imports": 0,
        "neural_forwards": 0,
        "autograd_or_optimizer_calls": 0,
        "frozen_scientific_source_changes": 0,
    }
    path = ROOT / "audit/RECURSIVE_PROPERNESS_ROOT_PEER_V1.json"
    path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "receipt": str(path), "sha256": digest(path)}))


if __name__ == "__main__":
    main()
