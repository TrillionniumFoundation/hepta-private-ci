"""Finite exact witnesses for the continuous-weight residual verifier.

The candidate module is called as the implementation under test. Objective,
constraint, continuous optima and uncertainty worlds are also reconstructed
from separate scalar formulas below. No grid is described as a proof of
continuous optimality; the zero KKT residual and completing square provide it.
"""

import argparse
from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import finite_policy_calibration_qp_v1 as candidate


def build(*, q=F(3, 4), means=(F(7, 8), F(5, 8)), capped_cost=False):
    return candidate.make_problem(
        objective_id="finite-reference/global-single-harmonic/path-payoff-v1",
        population_id="finite-reference/declared-conditional-output-v1",
        policy_ids=("whole-policy-always-0", "whole-policy-always-1"),
        inverse_means=means,
        output_laws=((F(1), F(0)), (F(0), F(1))),
        target_law=(1 - q, q),
        kernel=((F(1), F(0)), (F(0), F(1))),
        calibration_cap=F(1, 200),
        constraint_rows=((F(0), F(1)),) if capped_cost else (),
        constraint_bounds=(F(3, 4),) if capped_cost else (),
    )


def must_reject(function, label):
    try:
        function()
    except (ValueError, TypeError):
        return label
    raise AssertionError("Invalid premise was accepted: " + label)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Original evidence must not be overwritten")
    problem = build()
    optimum_p, optimum_m = F(4, 5), F(27, 40)
    optimum = candidate.certify(
        problem, (1 - optimum_p, optimum_p), calibration_multiplier=F(5, 4)
    )
    assert optimum["simplex_first_order_residual"] == 0
    assert optimum["complementarity_residual"] == 0
    assert optimum["candidate_inverse_value"] == optimum_m
    assert optimum["candidate_utility"] == F(40, 27)
    assert optimum["lagrangian_gradient"] == (F(3, 4), F(3, 4))
    assert optimum["zero_residual_exact_global_optimum_in_declared_hull"]

    # Direct laws: h(p)=2(p-3/4)^2 and m(p)=7/8-p/4.
    feasible_grid = []
    grid_certificates = 0
    for p in (F(index, 100) for index in range(101)):
        w = (1 - p, p)
        h_direct = 2 * (p - F(3, 4)) ** 2
        m_direct = F(7, 8) - p / 4
        assert candidate.calibration(problem, w) == h_direct
        if h_direct > F(1, 200):
            continue
        feasible_grid.append(p)
        assert F(7, 10) <= p <= optimum_p
        assert m_direct >= optimum_m
        for multiplier in (F(0), F(1, 2), F(5, 4), F(2)):
            cert = candidate.certify(problem, w, calibration_multiplier=multiplier)
            manual_gradient = (
                F(7, 8) + 2 * multiplier * (1 - p - F(1, 4)),
                F(5, 8) + 2 * multiplier * (p - F(3, 4)),
            )
            manual_rho = (
                (1 - p) * manual_gradient[0]
                + p * manual_gradient[1]
                - min(manual_gradient)
            )
            manual_gap = manual_rho + multiplier * (F(1, 200) - h_direct)
            assert cert["lagrangian_gradient"] == manual_gradient
            assert cert["inverse_gap_upper_from_residual"] == manual_gap
            assert cert["dual_lower_bound"] <= optimum_m <= m_direct
            assert m_direct - optimum_m <= manual_gap
            assert F(40, 27) - 1 / m_direct <= cert["utility_gap_upper"]
            grid_certificates += 1

    repairs = []
    for p in (F(0), F(1, 4), F(1, 2), F(9, 10), F(1)):
        repaired = candidate.repair_to_baseline(problem, (1 - p, p), (F(1, 4), F(3, 4)))
        new_p = repaired["repaired_weights"][1]
        assert 2 * (new_p - F(3, 4)) ** 2 <= F(1, 200)
        assert F(7, 10) <= new_p <= F(4, 5)
        repairs.append(repaired)

    constrained = build(capped_cost=True)
    constrained_optimum = candidate.certify(
        constrained,
        (F(1, 4), F(3, 4)),
        calibration_multiplier=F(0),
        affine_multipliers=(F(1, 4),),
    )
    assert constrained_optimum["zero_residual_exact_global_optimum_in_declared_hull"]
    assert constrained_optimum["candidate_inverse_value"] == F(11, 16)
    assert constrained_optimum["lagrangian_gradient"] == (F(7, 8), F(7, 8))

    # Uniform coefficient-error assumptions are constructed explicitly here.
    # They are not inferred from observed data or treated as confidence bounds.
    robust = candidate.certify_under_uniform_errors(
        problem,
        (F(1, 4), F(3, 4)),
        calibration_multiplier=F(5, 4),
        inverse_mean_error=F(1, 1000),
        calibration_error=F(1, 250),
    )
    worlds = []
    for shift, delta0, delta1 in product(
        (F(-1, 1000), F(0), F(1, 1000)),
        (F(-1, 1000), F(1, 1000)),
        (F(-1, 1000), F(1, 1000)),
    ):
        q = F(3, 4) + shift
        means = (F(7, 8) + delta0, F(5, 8) + delta1)
        assert means[1] < means[0]
        # Difference between true and estimated h is affine in p, so its
        # absolute supremum over [0,1] occurs at one of these two endpoints.
        worst_h_error = max(
            abs(2 * (p - q) ** 2 - 2 * (p - F(3, 4)) ** 2) for p in (F(0), F(1))
        )
        assert worst_h_error <= F(1, 250)
        true_optimum_p = q + F(1, 20)
        true_optimum_m = (1 - true_optimum_p) * means[0] + true_optimum_p * means[1]
        true_candidate_m = F(1, 4) * means[0] + F(3, 4) * means[1]
        assert 2 * (F(3, 4) - q) ** 2 <= F(1, 200)
        assert robust["true_optimal_inverse_lower_bound"] <= true_optimum_m
        assert true_candidate_m <= robust["true_candidate_inverse_upper_bound"]
        assert true_candidate_m - true_optimum_m <= robust["true_inverse_gap_upper"]
        assert (
            1 / true_optimum_m - 1 / true_candidate_m
            <= robust["true_utility_gap_upper"]
        )
        worlds.append(
            {
                "target_probability": q,
                "inverse_means": means,
                "exact_uniform_calibration_error": worst_h_error,
                "continuous_true_optimum_p": true_optimum_p,
                "continuous_true_optimum_inverse": true_optimum_m,
            }
        )

    negatives = [
        must_reject(
            lambda: candidate.certify(
                problem, (F(0), F(1)), calibration_multiplier=F(1)
            ),
            "calibration-infeasible probability vector",
        ),
        must_reject(
            lambda: candidate.certify(
                problem, (F(-1), F(2)), calibration_multiplier=F(1)
            ),
            "negative probability",
        ),
        must_reject(
            lambda: candidate.certify(
                problem, (F(1, 4), F(3, 4)), calibration_multiplier=F(-1)
            ),
            "negative dual multiplier",
        ),
        must_reject(
            lambda: candidate.certify(
                replace(problem, A=((F(-1), F(0)), (F(0), F(-1)))),
                (F(1, 4), F(3, 4)),
                calibration_multiplier=F(1),
            ),
            "forged derived quadratic coefficients",
        ),
        must_reject(
            lambda: candidate.require_psd(((F(0), F(1)), (F(1), F(0)))),
            "symmetric but indefinite kernel",
        ),
        must_reject(
            lambda: candidate.certify_under_uniform_errors(
                problem,
                (F(1, 5), F(4, 5)),
                calibration_multiplier=F(5, 4),
                inverse_mean_error=F(0),
                calibration_error=F(1, 1000),
            ),
            "exact-boundary point lacks robust feasibility margin",
        ),
        must_reject(lambda: candidate.rational(0.5), "implicit binary floating input"),
    ]
    result = {
        "schema": "hepta.finite-whole-policy-calibration.exact-reference-check.v1",
        "status": "all_exact_checks_passed",
        "verifier_module_sha256": sha256(
            Path(candidate.__file__).read_bytes()
        ).hexdigest(),
        "checker_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "problem_binding": problem.binding,
        "continuous_calibration_constrained_optimum": optimum,
        "continuous_additional_expected_cost_optimum": constrained_optimum,
        "independent_scalar_formulas_match_101_probability_points": True,
        "feasible_probability_grid_points": len(feasible_grid),
        "residual_certificates_at_four_fixed_multipliers": grid_certificates,
        "strictly_preserved_full_feasibility_repairs": repairs,
        "conditional_uniform_error_certificate": robust,
        "independently_reconstructed_uncertainty_worlds": worlds,
        "invalid_premise_rejections": negatives,
        "scope": {
            "rational_continuous_KKT_certificate_not_grid_optimality_claim": True,
            "data_derived_population_confidence_bounds": False,
            "Torch_neural_autograd_optimizer_random_draws": 0,
            "changes_to_any_frozen_scientific_source": 0,
            "general_nested_NDU_or_joint_neural_global_optimality_claim": False,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(candidate.wire(result), handle, sort_keys=True, indent=2)
        handle.write("\n")
    print(
        json.dumps(
            {
                "output": str(args.output.resolve()),
                "sha256": sha256(args.output.read_bytes()).hexdigest(),
                "residual_certificates": grid_certificates,
                "uncertainty_worlds": len(worlds),
            }
        )
    )


if __name__ == "__main__":
    main()
