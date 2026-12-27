"""Fixed finite-horizon domain; no data-dependent schedule or preference fit.

The original tight contract is retained separately before this NEW expanded
contract is formed.  Its schema is retained only for the unchanged Fraction
formula helper ABI; the expansion and its own source profile are explicit.
"""
from fractions import Fraction as F
from vendor import poisson_bounds as bounds

PROFILE = "ndu.modal4.absorbing-poisson.finite-horizon.v1"
HORIZON = F(1, 4)
STEPS = 4
ROUND_BITS = 192
OPTIMAL_BOX = (-F(1, 4), F(1))
ALL_POLICY_BOX = (-F(13, 16), F(1))
LOSS_MODE = "dissipative"
PAYOFF_WORD_BITS = 512
LAW_WORD_BITS = 128
COEFFICIENT_WORD_BITS = 64


def bit_size(value):
    if type(value) is not F:
        raise TypeError("Exact Fraction model word required")
    return max(abs(value.numerator).bit_length(), value.denominator.bit_length())


def contract_arguments(anchor):
    """Only arrange the retained original model's exact words for its ABI."""
    c = anchor["utility_coefficients"]
    p = anchor["nominal"]
    return dict(payoffs=tuple(b["Y"] for b in anchor["branches"]),
                weights=tuple(b["normalized_weights"] for b in anchor["branches"]),
                stop=anchor["u_terminal_Gstop_gross"], rate_caps=p["u"],
                resource_k=p["k"], budget=p["B"], rate_quadratic=p["d"],
                rho=c["rho"], kappa=c["kappa"], scale=c["A"],
                horizon=HORIZON, common_fee=anchor["old_cash_common"])


def expand_contract(original, anchor, resource, original_return):
    if original.get("schema") != bounds.SCHEMA or anchor["admitted"] is not True:
        raise ValueError("Original admitted model and full tight contract required")
    args = contract_arguments(anchor)
    correspondence = {"payoffs": "payoffs", "weights": "weights", "stop": "stop",
        "rate_caps": "rate_caps", "resource_k": "resource_k", "budget": "budget",
        "rate_quadratic": "rate_quadratic", "rho": "rho", "kappa": "kappa",
        "scale": "risk_scale", "horizon": "horizon", "common_fee": "common_fee_outside_driver"}
    if any(original[new] != args[old] for old, new in correspondence.items()):
        raise ValueError("Original source contract does not bind this exact model")
    rho, kappa, A = original["rho"], original["kappa"], original["risk_scale"]
    payoff_words = (original["stop"], original["common_fee_outside_driver"],
                    *(y for row in original["payoffs"] for y in row))
    law_words = tuple(w for row in original["weights"] for w in row)
    dyadic_coefficients = all(x.denominator & (x.denominator - 1) == 0
                              for x in (rho, kappa, A))
    gates = {
        "four_modes_two_original_atoms": len(original["payoffs"]) == 4
            and all(len(y) == len(w) == 2 for y, w in zip(original["payoffs"], original["weights"])),
        "same_resource_return": anchor["resource_embedding"] == resource,
        "explicit_capacity_k_u_d_one_and_B_one": resource["k"] == resource["u"] == (F(1),) * 4
            and original["rate_quadratic"] == (F(1),) * 4 and resource["B"] == F(1)
            and original["effective_caps"] == (F(1),) * 4,
        "lambda_one_is_budget_derived_not_sum_of_caps": original["rate_sum_cap"] == F(1),
        "declared_conservative_quadratic_cost_cap": original["quadratic_cost_cap"] == F(2),
        "frozen_coefficient_envelope": 0 <= rho <= F(1, 8) and 0 <= kappa <= F(1, 16)
            and 0 <= A <= F(1, 4),
        "exact_binary64_coefficients_within_word_gate": dyadic_coefficients
            and max(bit_size(x) for x in (rho, kappa, A)) <= COEFFICIENT_WORD_BITS,
        "exact_payoff_stop_and_common_word_gate": max(map(bit_size, payoff_words)) <= PAYOFF_WORD_BITS,
        "exact_normalized_positive_law_word_gate": max(map(bit_size, law_words)) <= LAW_WORD_BITS
            and all(all(w > 0 for w in row) and sum(row, F()) == 1 for row in original["weights"]),
        "tight_optimal_box_inside_fixed_optimal_box": OPTIMAL_BOX[0] <= original["optimal"]["box"][0]
            <= original["optimal"]["box"][1] <= OPTIMAL_BOX[1],
        "tight_all_policy_box_inside_fixed_all_policy_box": ALL_POLICY_BOX[0]
            <= original["all_policy"]["box"][0] <= original["all_policy"]["box"][1]
            <= ALL_POLICY_BOX[1],
        "fixed_quarter_horizon": original["horizon"] == HORIZON,
    }
    if not all(gates.values()):
        # The entire exception and original contract are retained by the caller;
        # no data-driven replacement domain, preference, grid or step count.
        raise ValueError("New finite-horizon admission: " + ",".join(k for k, v in gates.items() if not v))
    optimal = bounds._constants(OPTIMAL_BOX, F(1), F(2), rho, kappa, A)
    all_policy = bounds._constants(ALL_POLICY_BOX, F(1), F(2), rho, kappa, A)
    prior_checks = {
        "K_optimal_at_most_31_over_16": optimal["K"] <= F(31, 16),
        "speed_optimal_at_most_59_over_16": optimal["M_H"] <= F(59, 16),
        "K_common_at_most_71_over_32": all_policy["K"] <= F(71, 32),
        "common_child_margin_at_least_3_over_32": all_policy["child_monotonicity_margin"] >= F(3, 32),
        "fixed_hK_at_most_31_over_256": HORIZON / STEPS * optimal["K"] <= F(31, 256),
        "fixed_common_lower_barrier": OPTIMAL_BOX[0] - HORIZON * (A + F(2)) >= ALL_POLICY_BOX[0],
        "both_unchanged_strict_risk_domains": optimal["old_strict_risk_energy_scale_gate"]
            and all_policy["old_strict_risk_energy_scale_gate"],
    }
    if not all(prior_checks.values()):
        raise ArithmeticError("Fixed analytic domain proof failed")
    operational = dict(original)
    operational.update(optimal=optimal, all_policy=all_policy,
        all_policy_lower_curve={"intercept": OPTIMAL_BOX[0], "slope": -(A + F(2))},
        expanded_domain_profile=PROFILE, original_tight_contract_return=original_return,
        original_formula_counter_is_not_whole_run_count=True,
        domain_expansion_is_separate_from_original_return=True)
    return {"schema": PROFILE + ".domain", "admitted": True, "gates": gates,
        "prior_analytic_checks": prior_checks, "contract": operational,
        "original_tight_contract_return": original_return,
        "original_tight_boxes": {k: original[k]["box"] for k in ("optimal", "all_policy")},
        "fixed_optimal_box": OPTIMAL_BOX, "fixed_common_policy_box": ALL_POLICY_BOX,
        "steps": STEPS, "horizon": HORIZON, "loss_mode": LOSS_MODE,
        "representation_bits": 24, "enclosure_rounding_bits": ROUND_BITS,
        "no_automatic_domain_steps_precision_or_preference_changes": True,
        "independent_clock_and_absorption_are_new_model_definitions": True,
        "instantaneous_rate_resource_constraint_not_cumulative_hardware_budget": True,
        "no_original_model_native_target_or_H_calls": True}
