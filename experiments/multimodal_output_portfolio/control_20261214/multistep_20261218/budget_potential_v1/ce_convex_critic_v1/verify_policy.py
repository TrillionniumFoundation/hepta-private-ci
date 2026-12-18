"""Held-out risk points and physical masks; every actual regret is retained."""

from fractions import Fraction as F
import math
import mpmath as mp
from curve_bounds import encode_bound, envelopes, polynomial
from problem import decide, prediction
from records import number, pair, write_json
from reference import true_ce


def verify_policy(fit, root, recorder):
    coefficients, degree, key = fit["coefficients"], fit["degree"], fit["fit"]
    risks = (0.0,) if degree == 0 else tuple(j / 16 for j in range(33))
    bounds = envelopes(coefficients, degree)
    maximum_error = [mp.mpf(0), mp.mpf(0)]
    policy_rows, prediction_rows = [], []
    for eta in risks:
        scores = [prediction(coefficients, eta, action, degree) for action in (0, 1)]
        exact_polynomials = [
            polynomial(coefficients, F.from_float(eta), action, degree)
            for action in (0, 1)
        ]
        truths = [true_ce(eta, action) for action in (0, 1)]
        errors = [abs(number(score) - truth) for score, truth in zip(scores, truths)]
        maximum_error = [max(old, new) for old, new in zip(maximum_error, errors)]
        details = {
            "eta": eta,
            "scores": scores,
            "true_ce": [mp.nstr(value, 75) for value in truths],
            "actual_prediction_errors": [mp.nstr(value, 75) for value in errors],
        }
        recorder.check(
            "prediction",
            key + "/" + eta.hex(),
            [
                pair("action_" + str(action), scores[action], exact_polynomials[action])
                for action in (0, 1)
            ],
            {"finite_scores": all(math.isfinite(score) for score in scores)},
            details,
        )
        prediction_rows.append(details)
        for budget in (1, 2):
            action, actual_scores = decide(coefficients, eta, degree, budget)
            independently_legal = [a for a, cost in enumerate((1, 2)) if cost <= budget]
            expected_choice = sorted(
                independently_legal, key=lambda a: (-scores[a], a)
            )[0]
            best_ce = max(truths[a] for a in independently_legal)
            regret = best_ce - truths[action]
            regret_bound = (
                F(0)
                if budget == 1
                else 2 * max(item["actual_prediction_error"] for item in bounds)
            )
            row = {
                "eta": eta,
                "budget": budget,
                "chosen_action": action,
                "physical_cost": (1, 2)[action],
                "actual_scores": actual_scores,
                "true_selected_ce": mp.nstr(truths[action], 75),
                "true_best_ce": mp.nstr(best_ce, 75),
                "true_regret": mp.nstr(regret, 75),
                "whole_risk_regret_bound": str(number(regret_bound)),
            }
            recorder.check(
                "policy",
                key + "/" + eta.hex() + "/" + str(budget),
                [
                    pair(
                        "regret_bound",
                        regret,
                        0,
                        number(regret_bound) + mp.mpf("1e-60"),
                        0,
                    )
                ],
                {
                    "physical_feasibility": action in independently_legal,
                    "actual_float_argmax": action == expected_choice,
                    "nonnegative_true_regret": regret >= -mp.mpf("1e-60"),
                },
                row,
            )
            policy_rows.append(row)
    recorder.check(
        "envelope",
        key,
        [
            pair(
                "grid_error_action_" + str(action),
                maximum_error[action],
                0,
                number(bounds[action]["actual_prediction_error"]) + mp.mpf("1e-60"),
                0,
            )
            for action in (0, 1)
        ],
        {
            "registered_endpoint_coverage": risks[0] == 0
            and risks[-1] == (0 if degree == 0 else 2),
            "finite_nonnegative_bounds": all(
                mp.isfinite(number(item["actual_prediction_error"]))
                and item["actual_prediction_error"] >= 0
                for item in bounds
            ),
            "rounding_envelope_dominates_32u": all(
                item["floating_prediction_error"]
                >= F(32, 1 << 53) * (1 + item["coefficient_l1"])
                for item in bounds
            ),
        },
        {
            "scope": "eta=0 only"
            if degree == 0
            else "entire real [0,2] polynomial; represented risks for float",
            "conditional_binary64_assumptions": True,
            "bounds": encode_bound(bounds),
        },
    )
    result = {
        "fit": key,
        "prediction_rows": prediction_rows,
        "policy_rows": policy_rows,
        "whole_risk_bounds": encode_bound(bounds),
        "maximum_grid_prediction_error": [mp.nstr(x, 75) for x in maximum_error],
        "maximum_actual_grid_regret": max(
            float(row["true_regret"]) for row in policy_rows
        ),
        "unknown_content_generalization_claim": False,
        "sample_training": False,
    }
    write_json(root / (key + "_POLICY.json"), result)
    return result
