"""Fixed 18-case exact qualification. No exp, model, data or media evaluator."""
from fractions import Fraction as F
import traceback
from exact_portfolio import (MAX_INPUT_BITS, MAX_ROUTES, Route, solve, verify,
                             recursive_plan_catalog, floor_corner_catalog)
from fixtures import cases
from witness_check import check_witness


def run(store):
    counts = {"cases_passed": 0, "normal_solve_entries": 0, "normal_solve_returns": 0,
              "input_refusal_solve_entries": 0, "certificate_refusal_verify_entries": 0,
              "catalog_calls": 0, "analytic_feasible_witnesses": 0,
              "analytic_infeasible_witnesses": 0, "new_model_calls": 0,
              "new_exponential_calls": 0}
    store.operation_counts = counts
    returned_cases = {}

    def finish(name, diagnostic):
        store.put("checks/" + name + ".json", diagnostic)
        store.event("checked", name)
        counts["cases_passed"] += 1

    for case in cases():
        name = case["name"]
        store.check_time()
        store.put("inputs/" + name + ".json", case)
        store.event("attempt", name, operation="solve")
        counts["normal_solve_entries"] += 1
        returned = solve(case["routes"], case["ceiling"])
        counts["normal_solve_returns"] += 1
        store.put("returns/" + name + ".json", returned)
        store.event("returned_before_assert", name, operation="solve")
        store.check_time()
        diagnostic = check_witness(case, returned)
        key = "analytic_feasible_witnesses" if returned["feasible"] else "analytic_infeasible_witnesses"
        counts[key] += 1
        returned_cases[name] = returned
        finish(name, diagnostic)

    store.check_time()
    name = "deterministic_catalog_canonicalization"
    store.event("attempt", name, operation="recursive_plan_catalog")
    counts["catalog_calls"] += 1
    plans = recursive_plan_catalog()
    store.put("returns/" + name + ".json", {"plans": plans})
    store.event("returned_before_assert", name)
    store.check_time()
    expected = {(0,)} | {(a, b, c) for a in (1, 2) for b in (0, 1, 2) for c in (0, 1, 2)}
    if len(plans) != 19 or len(set(plans)) != 19 or set(plans) != expected:
        raise AssertionError("Nineteen reachable zero-floor plans")
    finish(name, {"count": 19, "scope": "history-visible deterministic relaxation",
                  "not_a_shared_finite_softmax_representation": True})

    name = "floor_catalog_reachability_and_collision"
    store.check_time()
    store.event("attempt", name, operation="floor_corner_catalog")
    counts["catalog_calls"] += 1
    tables = floor_corner_catalog()
    store.put("returns/" + name + ".json", {"tables": tables})
    store.event("returned_before_assert", name)
    store.check_time()
    multiplicity = {plan: 0 for plan in plans}
    allowed = []
    minimum_internal_reach = F(1)
    for table in tables:
        if len(table) != 5 or any(label not in (0, 1, 2) for label in table):
            raise AssertionError("Five declared internal decision labels")
        root = table[0]
        canonical = (0,) if root == 0 else ((1, table[1], table[2]) if root == 1
                                           else (2, table[3], table[4]))
        multiplicity[canonical] += 1
        root_policy = tuple(F(1, 16) + F(13, 16) * (j == root) for j in range(3))
        minimum_internal_reach = min(minimum_internal_reach,
                                     root_policy[1] / 2, root_policy[2] / 2)
        # Declared synthetic visible-group equality only; no actual state is generated.
        if table[1] == table[3]:
            allowed.append(table)
    diagnostic = {"total_tables": len(tables), "canonical_multiplicities":
                  [{"plan": plan, "multiplicity": multiplicity[plan]} for plan in plans],
                  "conditional_innovation_plus": F(1, 2),
                  "minimum_depth1_history_probability": minimum_internal_reach,
                  "declared_visible_groups": (0, 1, 2, 1, 3),
                  "collision_admitted_tables": tuple(allowed),
                  "collision_admitted_count": len(allowed)}
    store.put("derived/" + name + ".json", diagnostic)
    if (len(tables) != 243 or len(set(tables)) != 243
            or multiplicity[(0,)] != 81
            or any(multiplicity[plan] != 9 for plan in plans if plan != (0,))
            or minimum_internal_reach != F(1, 32) or len(allowed) != 81):
        raise AssertionError("Positive floor cannot discard unselected root branches")
    finish(name, {"scope": "fixed binary-positive synthetic law; caller enforces actual information classes",
                  "count": 243, "collision_count": 81})

    baseline = returned_cases["unique_active_pair"]
    fixed = next(case for case in cases() if case["name"] == "unique_active_pair")
    refused = (
        ("float_coefficient", "solve", {"routes": (Route("bad", 1.0, F(1)),), "ceiling": F(2)}),
        ("duplicate_name", "solve", {"routes": (Route("a", F(1), F(1)),
                                                Route("a", F(2), F(2))), "ceiling": F(3)}),
        ("route_count_bound", "solve", {"routes": tuple(Route(str(i), F(1), F(1))
                                               for i in range(MAX_ROUTES + 1)), "ceiling": F(2)}),
        ("input_word_bound", "solve", {"routes": (Route("large", F(1 << MAX_INPUT_BITS), F(1)),),
                                        "ceiling": F(2)}),
        ("bool_ceiling", "solve", {"routes": (Route("a", F(1), F(1)),), "ceiling": True}),
        ("non_boolean_result_status", "verify", {"result": {**baseline, "feasible": None}}),
        ("infeasible_primal_forgery", "verify", {"result": {
            **baseline, "weights": (F(), F(1), F()), "ndu_loss": F(1),
            "external_moment": F(5), "support": (1,)}}),
        ("negative_dual_price", "verify", {"result": {
            **baseline, "dual": {**baseline["dual"], "price": F(-1)}}}),
    )
    for name, operation, inputs in refused:
        store.check_time()
        store.put("inputs/" + name + ".json", {"operation": operation, **inputs})
        store.event("attempt", name, operation=operation, expected_refusal="ValueError")
        failure = None
        unexpected_return = None
        try:
            if operation == "solve":
                counts["input_refusal_solve_entries"] += 1
                unexpected_return = solve(inputs["routes"], inputs["ceiling"])
            else:
                counts["certificate_refusal_verify_entries"] += 1
                unexpected_return = verify(fixed["routes"], fixed["ceiling"], inputs["result"])
        except Exception as exc:
            failure = {"type": type(exc).__name__, "message": str(exc),
                       "traceback": traceback.format_exc()}
        store.put("returns/" + name + ".json",
                  {"exception": failure, "unexpected_return": unexpected_return})
        store.event("returned_before_assert", name, operation=operation)
        store.check_time()
        if failure is None or failure["type"] != "ValueError":
            raise AssertionError("Expected exact contract refusal: " + name)
        finish(name, {"expected_exception_observed": "ValueError"})

    expected = {"cases_passed": 18, "normal_solve_entries": 8, "normal_solve_returns": 8,
                "input_refusal_solve_entries": 5, "certificate_refusal_verify_entries": 3,
                "catalog_calls": 2, "analytic_feasible_witnesses": 7,
                "analytic_infeasible_witnesses": 1, "new_model_calls": 0,
                "new_exponential_calls": 0}
    store.put("COUNTERS.json", {"observed": counts, "expected": expected,
                               "primitive_fraction_operation_count_is_not_claimed": True})
    if counts != expected:
        raise AssertionError("Fixed matrix/call counts differ")
    return {"status": "PASSED", "counts": counts, "case_names": tuple(case["name"] for case in cases())
            + ("deterministic_catalog_canonicalization", "floor_catalog_reachability_and_collision")
            + tuple(item[0] for item in refused),
            "solver_scope": "exact declared finite menu only",
            "data_model_media_exp_calls": 0,
            "same_support_policy_semantics": "collision example is synthetic; original deployment requires its own visible equivalence classes"}
