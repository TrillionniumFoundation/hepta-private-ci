"""Independent evaluation of one frozen-feature solve and every selected policy."""
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math

import numpy as np

from finite_checks import path_rows
from linear_head import NAMES, choose_policy, fit_heads, predict
from oracle import all_policies, decimal_fraction, exact_polynomial, fraction_record
from oracle import full_path_values, terminal_value, uniform_bound
from transformed import ExponentialClock, ce_from_u, g, project_terminal


def fit_checks(graphs, protocol, output, record):
    actions = graphs["mixed_c12"]["fast"]
    coefficients, fitted = fit_heads(actions)
    coefficients.setflags(write=False)
    coefficient_digest = hashlib.sha256(coefficients.tobytes()).hexdigest()
    (output / "FIT.json").write_text(json.dumps(fitted, indent=2, allow_nan=False) + "\n")
    with (output / "FIT_ARRAYS.npz").open("xb") as stream:
        np.savez_compressed(stream, coefficients=coefficients,
                            training_risks=np.array(fitted["training_risks"]),
                            targets=np.array(fitted["training_targets"]))
    tolerance = Decimal(str(protocol["scalar_tolerance"]))
    record("fit_solve", fitted["rank"] == 9 and fitted["least_squares_calls"] == 1
           and fitted["normal_equation_max_abs"] <= protocol["normal_equation_tolerance"],
           rank=fitted["rank"], normal_equation_max_abs=fitted["normal_equation_max_abs"],
           singular_values=fitted["singular_values"], coefficient_sha256=coefficient_digest)
    for i, eta in enumerate(fitted["training_risks"]):
        for column, action in enumerate(actions):
            exact = terminal_value(action, eta)
            target = fitted["training_targets"][i][column]
            error = abs(Decimal.from_float(target) - exact)
            record("training_target", error <= tolerance, point=i, eta=eta, action=action.name,
                   target=target, exact=str(exact), error=float(error))

    bounds, bound_records = {}, {}
    for column, action in enumerate(actions):
        bound, details = uniform_bound(coefficients[:, column], action)
        bounds[action.name], bound_records[action.name] = bound, details
        record("uniform_bound", bound > 0 and math.isfinite(float(bound)),
               action=action.name, **details)
    risks = protocol["validation_risks"]
    record("risk_split", len(risks) == len(set(risks)) == 38
           and not set(risks).intersection(fitted["training_risks"]),
           training_points=64, independent_risk_points=len(risks),
           content_independence_claim=False)
    validation = []
    for eta in risks:
        for column, action in enumerate(actions):
            raw = predict(coefficients, eta, column)
            projected, projection = project_terminal(raw, eta)
            exact = terminal_value(action, eta)
            polynomial = decimal_fraction(exact_polynomial(coefficients[:, column], eta))
            rounding = Fraction(1, 2 ** 38) * (
                1 + sum(abs(Fraction.from_float(float(c))) for c in coefficients[:, column]))
            raw_error = abs(Decimal.from_float(raw) - exact)
            error = abs(Decimal.from_float(projected) - exact)
            evaluation_error = abs(Decimal.from_float(raw) - polynomial)
            eta_decimal = Decimal.from_float(float(eta))
            moment = 1 - eta_decimal * Decimal.from_float(projected)
            prediction_ce = ce_from_u(projected, eta)
            exact_prediction_ce = Decimal.from_float(projected) if eta == 0 else -moment.ln() / eta_decimal
            ce_error = abs(Decimal.from_float(prediction_ce) - exact_prediction_ce)
            fraction_moment = 1 - Fraction.from_float(float(eta)) * Fraction.from_float(projected)
            passed = (raw_error <= decimal_fraction(bounds[action.name]) + tolerance
                      and error <= decimal_fraction(bounds[action.name]) + tolerance
                      and evaluation_error <= decimal_fraction(rounding) + tolerance
                      and ce_error <= tolerance and fraction_moment >= Fraction(1, 256))
            row = {"eta": eta, "action": action.name, "raw_u": raw, "projected_u": projected,
                   "exact_u": str(exact), "raw_error": float(raw_error),
                   "projected_error": float(error), "polynomial_evaluation_error": float(evaluation_error),
                   "prediction_ce": prediction_ce, "prediction_ce_numeric_error": float(ce_error),
                   "projection": projection, "exact_projected_moment": str(moment)}
            record("heldout_head", passed, **row)
            validation.append(row)
    for eta in protocol["risks"]:
        for value in (-1e6, 0., 1e6):
            projected, projection = project_terminal(value, eta)
            moment = 1 - Fraction.from_float(float(eta)) * Fraction.from_float(projected)
            record("projection_margin", moment >= Fraction(1, 256)
                   and math.isfinite(ce_from_u(projected, eta)), eta=eta, input=value,
                   projected=projected, projection=projection,
                   exact_moment_numerator=str(moment.numerator), exact_moment_denominator=str(moment.denominator))

    epsilon = max(bounds.values())
    u_bound, ce_bound = decimal_fraction(4 * epsilon), decimal_fraction(972 * epsilon)
    policies = []
    for name, graph in graphs.items():
        controller = ExponentialClock(graph)
        for eta in risks:
            for budget in protocol["budgets"]:
                policy, decisions = choose_policy(controller, coefficients, budget, eta)
                exact_u, exact_ce, moment, paths = full_path_values(graph, policy, budget, eta)
                best, _ = all_policies(graph, budget, eta)
                regret_u, regret_ce = best[0] - exact_u, best[1] - exact_ce
                estimated_terms = []
                for atom, decision in zip(graph["root"][0].atoms, decisions, strict=True):
                    chosen = next(c for c in decision["candidates"] if c["action"] == decision["chosen"])
                    estimated_terms.append(atom.probability * (
                        g(eta, atom.reward) + atom.discount * math.exp(-eta * atom.reward) * chosen["projected_u"]))
                estimated_u = math.fsum(estimated_terms)
                exact_law_recursive = controller.value_u("root", budget, eta, policy)[0]
                estimate_error = abs(Decimal.from_float(estimated_u) - exact_u)
                recursive_error = abs(Decimal.from_float(exact_law_recursive) - exact_u)
                passed = (regret_u >= -tolerance and regret_ce >= -tolerance
                          and regret_u <= u_bound + tolerance and regret_ce <= ce_bound + tolerance
                          and estimate_error <= decimal_fraction(2 * epsilon) + tolerance
                          and recursive_error <= tolerance and all(spent <= budget for _, _, spent in paths))
                row = {"profile": name, "eta": eta, "budget": budget, "policy": policy,
                       "decisions": decisions, "true_u": str(exact_u), "true_ce": str(exact_ce),
                       "best_u": str(best[0]), "best_ce": str(best[1]), "best_policy": best[2],
                       "u_regret": str(regret_u), "ce_regret": str(regret_ce),
                       "estimated_root_u": estimated_u, "estimated_root_ce": ce_from_u(estimated_u, eta),
                       "estimated_root_u_error": float(estimate_error),
                       "known_law_recursive_error": float(recursive_error), "paths": path_rows(paths)}
                record("fitted_policy", passed, **row)
                policies.append(row)
    if hashlib.sha256(coefficients.tobytes()).hexdigest() != coefficient_digest:
        raise AssertionError("Fitted parameters changed after the single solve")
    return {
        "head_fits": 1, "training_risks": 64, "heldout_risks": 38,
        "coefficient_sha256": coefficient_digest, "uniform_bounds": bound_records,
        "root_u_regret_bound": fraction_record(4 * epsilon),
        "root_ce_regret_bound": fraction_record(972 * epsilon),
        "heldout_heads": validation, "all_policy_records": "CASES.jsonl kind=fitted_policy",
        "max_u_regret": str(max(Decimal(row["u_regret"]) for row in policies)),
        "max_ce_regret": str(max(Decimal(row["ce_regret"]) for row in policies)),
        "policy_cases": len(policies), "backbone_calls": 0, "autodiff_steps": 0,
    }
