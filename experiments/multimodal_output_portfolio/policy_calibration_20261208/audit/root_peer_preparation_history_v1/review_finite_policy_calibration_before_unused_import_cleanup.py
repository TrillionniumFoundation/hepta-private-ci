"""Root independent exact peer; no candidate implementation is imported."""

from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scalar_certificate(p, multiplier, cost_multiplier=None):
    m = F(7, 8) - p / 4
    h = 2 * (p - F(3, 4)) ** 2
    slack = [F(1, 200) - h]
    gradient = [F(7, 8) - 2 * multiplier * (p - F(3, 4)),
                F(5, 8) + 2 * multiplier * (p - F(3, 4))]
    comp = multiplier * slack[0]
    if cost_multiplier is not None:
        slack.append(F(3, 4) - p)
        gradient[1] += cost_multiplier
        comp += cost_multiplier * slack[1]
    rho = (1 - p) * gradient[0] + p * gradient[1] - min(gradient)
    lower = m - comp - rho
    positive = max(F(5, 8), lower)
    return {
        "calibration": h,
        "constraint_slacks": slack,
        "lagrangian_gradient": gradient,
        "simplex_first_order_residual": rho,
        "complementarity_residual": comp,
        "lagrangian_at_candidate": m - comp,
        "dual_lower_bound": lower,
        "positive_lower_bound": positive,
        "candidate_inverse_value": m,
        "inverse_gap_upper_from_residual": rho + comp,
        "inverse_gap_upper_with_positive_bound": m - positive,
        "candidate_utility": 1 / m,
        "optimal_utility_upper_bound": 1 / positive,
        "utility_gap_upper": 1 / positive - 1 / m,
    }


def compare(observed, expected):
    for name, value in expected.items():
        if isinstance(value, list):
            assert list(map(F, observed[name])) == value, name
        else:
            assert F(observed[name]) == value, name


def four_policy_singular_example():
    kernel = ((F(1), F(1, 2), F(0)), (F(1, 2), F(1), F(0)), (F(0), F(0), F(1)))
    laws = ((F(1), F(0), F(0)), (F(0), F(1), F(0)),
            (F(0), F(0), F(1)), (F(1, 3),) * 3)
    target = (F(1, 5), F(3, 10), F(1, 2))
    means = (F(9, 10), F(11, 10), F(1), F(1))
    cap, multiplier = F(1, 400), F(2)
    optimum = (F(1, 4), F(1, 4), F(1, 2), F(0))
    another = (F(1, 20), F(1, 20), F(3, 10), F(3, 5))

    def law(weights):
        return [sum(weights[j] * laws[j][i] for j in range(4)) for i in range(3)]

    def bilinear(a, b):
        return sum(a[i] * kernel[i][j] * b[j] for i in range(3) for j in range(3))

    def h(weights):
        difference = [a - b for a, b in zip(law(weights), target)]
        return bilinear(difference, difference)

    def objective(weights):
        return sum(a * b for a, b in zip(means, weights))

    assert law(optimum) == law(another) == [F(1, 4), F(1, 4), F(1, 2)]
    assert h(optimum) == h(another) == cap
    assert objective(optimum) == objective(another) == 1
    difference = [a - b for a, b in zip(law(optimum), target)]
    gradient = [means[j] + 2 * multiplier * bilinear(laws[j], difference) for j in range(4)]
    assert gradient == [F(1)] * 4
    # K is strictly PD: its leading minors are 1, 3/4, 3/4.
    # P has four columns and three rows, so A=P'KP is singular PSD.
    assert kernel[0][0] * kernel[1][1] - kernel[0][1] ** 2 == F(3, 4)
    gap_checks, feasible = 0, 0
    for a in range(13):
        for b in range(13 - a):
            for c in range(13 - a - b):
                weights = (F(a, 12), F(b, 12), F(c, 12), F(12 - a - b - c, 12))
                displacement = [x - y for x, y in zip(law(weights), law(optimum))]
                lagrangian_gap = objective(weights) + multiplier * (h(weights) - cap) - 1
                assert lagrangian_gap == multiplier * bilinear(displacement, displacement) >= 0
                if h(weights) <= cap:
                    assert objective(weights) >= 1
                    feasible += 1
                gap_checks += 1
    return {
        "output_support": 3,
        "complete_policy_count": 4,
        "correlated_positive_definite_kernel": [[str(x) for x in row] for row in kernel],
        "derived_A_is_singular_PSD": True,
        "two_distinct_zero_gap_policy_weights": [[str(x) for x in row] for row in (optimum, another)],
        "unique_optimal_output_law_not_unique_policy_weights": list(map(str, law(optimum))),
        "continuous_global_inverse_optimum": "1",
        "calibration_cap": str(cap),
        "dual_multiplier": str(multiplier),
        "simplex_Lagrangian_gradient": ["1"] * 4,
        "independent_complete_square_gap_identities": gap_checks,
        "grid_feasible_points": feasible,
        "grid_is_not_used_as_continuous_optimality_proof": True,
    }


def main():
    pins = {
        "research/portfolio_control_v5/FINITE_POLICY_CALIBRATION_CONVEX_CERTIFICATE.zh-CN.md": "05e26eff8459f798ffdefae36c556e61566da6d2efea6058212dbb22c088d71f",
        "portfolio_math/finite_policy_calibration_qp_v1.py": "01168802f993f97cb2cfcc380b519b9509cbf2e54fcbe4edbc5ace0db6375ab4",
        "portfolio_math/verify_finite_policy_calibration_qp_v1.py": "af325e41eda940138d206af800d9f7029453ba97991721f71c5b28bf63217be5",
        "portfolio_math/FINITE_POLICY_CALIBRATION_QP_EXACT_CHECK_V1.json": "29434e1c4a95b1c93e6e0b27ac258660076ac4491d553a8648112b128bac431b",
    }
    for name, expected in pins.items():
        assert sha(ROOT / name) == expected, name
    author = json.loads((ROOT / "portfolio_math/FINITE_POLICY_CALIBRATION_QP_EXACT_CHECK_V1.json").read_bytes())
    compare(author["continuous_calibration_constrained_optimum"], scalar_certificate(F(4, 5), F(5, 4)))
    compare(author["continuous_additional_expected_cost_optimum"], scalar_certificate(F(3, 4), F(0), F(1, 4)))
    certificates = 0
    for p in (F(j, 100) for j in range(101)):
        h = 2 * (p - F(3, 4)) ** 2
        if h <= F(1, 200):
            assert F(7, 10) <= p <= F(4, 5)
            for multiplier in (F(0), F(1, 2), F(5, 4), F(2)):
                result = scalar_certificate(p, multiplier)
                assert result["dual_lower_bound"] <= F(27, 40) <= result["candidate_inverse_value"]
                assert F(40, 27) - result["candidate_utility"] <= result["utility_gap_upper"]
                certificates += 1
    assert certificates == author["residual_certificates_at_four_fixed_multipliers"] == 44
    for repair in author["strictly_preserved_full_feasibility_repairs"]:
        p = F(repair["original_weights"][1])
        violation = max(F(0), 2 * (p - F(3, 4)) ** 2 - F(1, 200))
        mixing = violation / (F(1, 200) + violation) if violation else F(0)
        repaired = (1 - mixing) * p + mixing * F(3, 4)
        assert F(repair["mixing_fraction"]) == mixing
        assert F(repair["repaired_weights"][1]) == repaired
        assert 2 * (repaired - F(3, 4)) ** 2 <= F(1, 200)
        assert F(repair["exact_inverse_objective_change"]) == (p - repaired) / 4

    robust = author["conditional_uniform_error_certificate"]
    point = scalar_certificate(F(3, 4), F(5, 4))
    compare(robust["point_certificate"], point)
    error_m, error_h = F(1, 1000), F(1, 250)
    lower = point["dual_lower_bound"] - error_m - F(5, 4) * error_h
    upper = point["candidate_inverse_value"] + error_m
    positive = max(lower, F(5, 8) - error_m)
    assert F(robust["true_optimal_inverse_lower_bound"]) == lower
    assert F(robust["true_candidate_inverse_upper_bound"]) == upper
    assert F(robust["true_inverse_gap_upper"]) == upper - lower
    assert F(robust["true_utility_gap_upper"]) == 1 / positive - 1 / upper
    for world in author["independently_reconstructed_uncertainty_worlds"]:
        target = F(world["target_probability"])
        m0, m1 = map(F, world["inverse_means"])
        supremum = max(abs(2 * (p - target) ** 2 - 2 * (p - F(3, 4)) ** 2) for p in (F(0), F(1)))
        assert supremum == F(world["exact_uniform_calibration_error"]) <= error_h
        optimum_p = target + F(1, 20)
        true_optimum = (1 - optimum_p) * m0 + optimum_p * m1
        actual = m0 / 4 + 3 * m1 / 4
        assert lower <= true_optimum and actual <= upper
        assert actual - true_optimum <= upper - lower
        assert 1 / true_optimum - 1 / actual <= 1 / positive - 1 / upper
    result = {
        "schema": "hepta.finite-policy-calibration-root-peer.v1",
        "status": "mathematical_and_independent_exact_checks_passed",
        "root_checker_sha256": sha(Path(__file__)),
        "pinned_author_artifacts": pins,
        "author_code_imports": 0,
        "independent_original_exact_KKT_certificates": 2,
        "independent_original_residual_certificates": certificates,
        "independent_feasibility_repairs": len(author["strictly_preserved_full_feasibility_repairs"]),
        "independent_uniform_error_worlds": len(author["independently_reconstructed_uncertainty_worlds"]),
        "additional_nontrivial_singular_hull": four_policy_singular_example(),
        "manual_mathematical_and_code_review": [
            "Whole-policy root coin before information gives a linear inverse objective, not arbitrary nested NDU",
            "Actual delivered joint law includes policy selection and stopping; conditional and marginal calibration differ",
            "Weak dual lower bound follows from a convex supporting plane on the entire simplex",
            "Zero KKT plus primal feasibility is sufficient without assuming Slater or a pre-solved dual",
            "PSD Schur pivots correctly reject nonzero off-diagonals at a zero diagonal",
            "Certificate reconstructs A,b,c from the bound complete probability laws",
            "Baseline mixing uses true feasibility and does not silently normalize invalid probabilities",
            "Uniform-error lower bound uses original caps and includes objective and constraint uncertainty",
            "Positive utility bounds are omitted when estimated inverse lower bounds are not positive",
            "Probability-estimation assumptions, observer validity and true confidence bounds remain external",
        ],
        "Torch_imports": 0,
        "neural_or_optimizer_calls": 0,
        "frozen_scientific_source_changes": 0,
    }
    path = ROOT / "audit/FINITE_POLICY_CALIBRATION_ROOT_PEER_V1.json"
    with path.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"receipt": str(path), "sha256": sha(path),
                      "additional_hull_identities": result["additional_nontrivial_singular_hull"]["independent_complete_square_gap_identities"]}))


if __name__ == "__main__":
    main()
