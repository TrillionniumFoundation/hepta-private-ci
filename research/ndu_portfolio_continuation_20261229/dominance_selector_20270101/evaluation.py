"""Nine-root evaluation with a separate, non-executable response schema."""
from decimal import Decimal, localcontext
from fractions import Fraction
import time

from shared_capture_conditional_selector_v1.conditional_law import SCALE, rational
from shared_capture_conditional_selector_v1.portfolio_catalog import PROFILE_SPEC, PRICE_SPEC
from shared_capture_conditional_selector_v1.return_contract import digest, sha
from shared_capture_conditional_selector_qualification_v1 import qualification_reference as reference

from dominance import dominant_plan

COST_RULE = dict(schema="hepta.dominance-evaluation-cost.v1", fixed_ticks=1_000_000,
    setup_and_decision_owner_operations=3, owner_operation_ticks=100_000,
    completed_residual_evaluation_ticks=1,
    bounded_support_and_dominance_algebra_covered_by_fixed_ticks=True,
    host_seconds_and_storage_additional=True, hardware_speedup_claim=False)


def evaluate(paid, law, source_generation, bank_raw_sha256, observed_owner_query_digest):
    """Evaluate an audited observation; this reply cannot commit an owner decision.

    An actual live integration must mint a new owner objective/version. Reusing
    the old paid observation here does not change the old run or its charges.
    """
    for name, value in (("source", source_generation), ("bank", bank_raw_sha256),
                        ("observed owner query", observed_owner_query_digest)):
        sha(value, name)
    started = time.perf_counter()
    selected, proof = dominant_plan(paid, law)
    roots = []
    rates = [s["fee_rate_ticks"] for s in selected["steps"]]
    if rates != reference.independent_rates(selected["image"], selected["video"]):
        raise ValueError("original generation fee schedule")
    terminals = [Fraction(x, SCALE) for x in law.terminal_ticks(selected["image"], selected["video"])]
    fee = COST_RULE["fixed_ticks"] + 3 * COST_RULE["owner_operation_ticks"] + 9 * 283
    with localcontext() as context:
        context.prec = 90
        generation_value = reference.fixed_value(terminals, rates, roots)
        full_value = reference.inverse(generation_value - reference.dec(Fraction(fee, SCALE)), roots)
    if len(roots) != 9 or sum(r["iterations"] + 3 for r in roots) != 2547:
        raise ValueError("eight generation roots and one priced setup root")
    n = len(proof["feasible_plan_keys"])
    full_scan_fee = 1_300_000 + (8 * n + 1) * 283
    dt, rho, lam, _, _, _ = reference.PROFILE
    saved_cost = Fraction(full_scan_fee - fee, SCALE)
    objective = dict(schema="hepta.dominance-evaluation-objective.v1",
        original_generation_profile=PROFILE_SPEC, original_prices=PRICE_SPEC,
        evaluation_setup_cost=COST_RULE, source_generation=source_generation)
    return dict(schema="hepta.dominance-evaluation.v1", authority="DENY_ALL",
        owner_commit_eligible=False, original_owner_run_mutated=False,
        source_generation=source_generation, bank_raw_sha256=bank_raw_sha256,
        observed_owner_query_digest=observed_owner_query_digest,
        paid_query_digest=paid.identity(), original_objective_digest=paid.objective_digest,
        evaluation_objective_digest=digest(objective), evaluation_objective=objective,
        law=law.report(), dominance=proof, selected_key=selected["key"],
        selected_plan=selected, selected_generation_value=str(generation_value),
        full_setup_ndu_value=str(full_value), feasible_plan_keys=proof["feasible_plan_keys"],
        uncomputed_plan_values_omitted=True, setup_fee_ticks=fee,
        counterfactual_full_scan_fee_ticks=full_scan_fee,
        exact_setup_improvement_bounds=[rational(saved_cost / (1 + dt * rho)),
                                       rational(saved_cost / (1 + dt * (rho - lam)))],
        numerical=dict(precision=90, completed_roots=9, residual_evaluations=2547,
            maximum_residual=str(max(Decimal(r["residual"]) for r in roots)),
            termination_residual_tolerance=str(reference.ROOT_TOL), roots=roots,
            numerical_certified_interval=None),
        host_seconds=time.perf_counter() - started, native_calls=0, neural_calls=0,
        model_parameter_edits=0, future_target_access=False,
        true_conditional_error_bound=None, production_adoption=False)


def validate_evaluation(value, paid, law, source_generation, bank_raw_sha256,
                        observed_owner_query_digest):
    """Reject incompatible identity, dominance, omitted-value or work declarations."""
    plan, proof = dominant_plan(paid, law)
    if (value.get("schema") != "hepta.dominance-evaluation.v1"
            or value.get("authority") != "DENY_ALL" or value.get("owner_commit_eligible") is not False
            or value.get("original_owner_run_mutated") is not False
            or value.get("uncomputed_plan_values_omitted") is not True
            or "decimal_values" in value or "predictions" in value
            or value.get("source_generation") != source_generation
            or value.get("bank_raw_sha256") != bank_raw_sha256
            or value.get("observed_owner_query_digest") != observed_owner_query_digest
            or value.get("paid_query_digest") != paid.identity()
            or value.get("original_objective_digest") != paid.objective_digest
            or value.get("law") != law.report() or value.get("dominance") != proof
            or value.get("selected_key") != plan["key"] or value.get("selected_plan") != plan
            or value.get("feasible_plan_keys") != proof["feasible_plan_keys"]):
        raise ValueError("exact separate evaluation identity and dominance")
    numeric = value["numerical"]
    roots = numeric["roots"]
    expected_objective = dict(schema="hepta.dominance-evaluation-objective.v1",
        original_generation_profile=PROFILE_SPEC, original_prices=PRICE_SPEC,
        evaluation_setup_cost=COST_RULE, source_generation=source_generation)
    full_scan_fee = 1_300_000 + (8 * len(proof["feasible_plan_keys"]) + 1) * 283
    delta_cost = Fraction(full_scan_fee - 1_302_547, SCALE)
    dt, rho, lam, _, _, _ = reference.PROFILE
    expected_bounds = [rational(delta_cost / (1 + dt * rho)),
                       rational(delta_cost / (1 + dt * (rho - lam)))]
    if (numeric["precision"] != 90 or numeric["completed_roots"] != 9
            or numeric["residual_evaluations"] != 2547 or len(roots) != 9
            or any(r["iterations"] != 280 or not Decimal(0) <= Decimal(r["residual"]) <= reference.ROOT_TOL
                   or not Decimal(-4) <= Decimal(r["value"]) <= 0 for r in roots)
            or value["selected_generation_value"] != roots[7]["value"]
            or value["full_setup_ndu_value"] != roots[8]["value"]
            or value["setup_fee_ticks"] != 1_302_547
            or value["counterfactual_full_scan_fee_ticks"] != full_scan_fee
            or value["exact_setup_improvement_bounds"] != expected_bounds
            or value["evaluation_objective"] != expected_objective
            or value["evaluation_objective_digest"] != digest(expected_objective)
            or Decimal(numeric["maximum_residual"]) != max(Decimal(r["residual"]) for r in roots)
            or Decimal(numeric["termination_residual_tolerance"]) != reference.ROOT_TOL
            or numeric["numerical_certified_interval"] is not None
            or value["true_conditional_error_bound"] is not None
            or value["production_adoption"] is not False
            or value["future_target_access"] is not False
            or any(type(value[k]) is not int or value[k] != 0
                   for k in ("native_calls", "neural_calls", "model_parameter_edits"))):
        raise ValueError("nine-root response, same fixed fee and original numeric profile")
    # Arithmetic-only linkage checks; no additional H residual evaluations.
    # Independent post-run diagnostics evaluate all retained roots at precision 110.
    with localcontext() as context:
        context.prec = 90
        terminal = [reference.dec(Fraction(x, SCALE)) for x in
                    law.terminal_ticks(plan["image"], plan["video"])]
        mean = sum(terminal, Decimal(0)) / len(terminal)
        variance = sum(((x - mean) ** 2 for x in terminal), Decimal(0)) / len(terminal)
        beta = reference.dec(reference.PROFILE[3])
        fees = [s["fee_rate_ticks"] for s in plan["steps"]]
        first_argument = mean - reference.dec(Fraction(fees[-1], SCALE)) - beta * ((1 + variance).sqrt() - 1)
        expected_arguments = [first_argument]
        expected_arguments.extend(Decimal(roots[k - 1]["value"]) - reference.dec(Fraction(fees[7 - k], SCALE))
                                  for k in range(1, 8))
        expected_arguments.append(Decimal(roots[7]["value"]) - reference.dec(Fraction(1_302_547, SCALE)))
        if any(Decimal(row["argument"]) != argument for row, argument in zip(roots, expected_arguments)):
            raise ValueError("original eight-stage and common setup argument linkage")
    return True
