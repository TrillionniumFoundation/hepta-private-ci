"""Exact one-gate LP, with complete visible grouping and primal/dual witnesses."""
from fractions import Fraction
from functools import cmp_to_key
from lp_arithmetic import Arithmetic
from lp_contracts import admit, ZERO, ONE


def aggregate(problem, arithmetic):
    records, free, fixed_a, fixed_e = [], [], ZERO, ZERO
    for group in problem.groups:
        actions = {}
        for action in group.allowed:
            a = arithmetic.total(arithmetic.mul(problem.contexts[i].weight,
                problem.contexts[i].actions[action].ndu) for i in group.rows)
            e = arithmetic.total(arithmetic.mul(problem.contexts[i].weight,
                problem.contexts[i].actions[action].external) for i in group.rows)
            actions[action] = {"A": a, "E": e}
        record = {"ordinal": group.ordinal, "visible": group.visible,
                  "rows": group.rows, "allowed": group.allowed, "action_moments": actions}
        if len(group.allowed) == 1:
            action = group.allowed[0]
            record["forced_query_probability"] = Fraction(action)
            fixed_a = arithmetic.add(fixed_a, actions[action]["A"])
            fixed_e = arithmetic.add(fixed_e, actions[action]["E"])
        else:
            a = arithmetic.sub(actions[1]["A"], actions[0]["A"])
            b = arithmetic.sub(actions[1]["E"], actions[0]["E"])
            b_sign = arithmetic.cmp(b, ZERO)
            q_e = ONE if b_sign < 0 or (b_sign == 0 and arithmetic.cmp(a, ZERO) < 0) else ZERO
            variable = {"ordinal": group.ordinal, "A_stop": actions[0]["A"],
                        "E_stop": actions[0]["E"], "a": a, "b": b,
                        "b_sign": b_sign, "q_external_minimum": q_e}
            free.append(variable)
            record["variable"] = variable
        records.append(record)
    a0 = arithmetic.add(fixed_a, arithmetic.total(v["A_stop"] for v in free))
    e0 = arithmetic.add(fixed_e, arithmetic.total(v["E_stop"] for v in free))
    e_min = arithmetic.add(e0, arithmetic.total(v["b"] for v in free if v["b_sign"] < 0))
    return records, free, fixed_a, fixed_e, a0, e0, e_min


def evaluate_rows(problem, q_by_group, arithmetic):
    rows, all_a, all_e, work = [], [], [], 0
    for group in problem.groups:
        q = q_by_group[group.ordinal]
        if arithmetic.cmp(q, ZERO) < 0 or arithmetic.cmp(q, ONE) > 0:
            raise AssertionError("Constructed policy escaped its closed box")
        for i in group.rows:
            row = problem.contexts[i]
            a_terms, e_terms, support = [], [], []
            for action, probability in ((0, arithmetic.sub(ONE, q)), (1, q)):
                if arithmetic.cmp(probability, ZERO) == 0:
                    continue
                if action not in group.allowed:
                    raise AssertionError("Positive policy mass on an illegal action")
                physical = row.actions[action]
                a_terms.append(arithmetic.mul(probability, physical.ndu))
                e_terms.append(arithmetic.mul(probability, physical.external))
                support.append({"action": action, "probability": probability,
                                "max_work": physical.max_work})
                work = max(work, physical.max_work)
            row_a, row_e = arithmetic.total(a_terms), arithmetic.total(e_terms)
            all_a.append(arithmetic.mul(row.weight, row_a))
            all_e.append(arithmetic.mul(row.weight, row_e))
            rows.append({"id": row.identifier, "row": i, "group": group.ordinal,
                         "weight": row.weight, "query_probability": q,
                         "conditional_A": row_a, "conditional_E": row_e,
                         "possible_action_support": support})
    rows.sort(key=lambda row: row["row"])
    return {"rows": rows, "A": arithmetic.total(all_a), "E": arithmetic.total(all_e),
            "maximum_possible_work": work}


def solve(raw, arithmetic=None):
    arithmetic = arithmetic or Arithmetic()
    problem = admit(raw, arithmetic)
    result = {"schema": "hepta.visible-gate.exact-result.v1", "input_sha256": problem.input_sha256,
              "identities": problem.identities, "budget": problem.budget, "cap": problem.cap,
              "numeric_semantics": "exact supplied rational complete-action moments",
              "visible_group_mapping": [{"ordinal": g.ordinal, "visible": g.visible,
                  "rows": g.rows, "allowed": g.allowed} for g in problem.groups],
              "status": "pending"}
    impossible = [g for g in problem.groups if not g.allowed]
    if impossible:
        result.update(status="no_admissible_shared_action", impossible_groups=[{
            "ordinal": g.ordinal, "visible": g.visible, "rows": g.rows,
            "row_legal_actions": [{"row": i, "legal": tuple(j for j in (0, 1)
                if problem.contexts[i].actions[j] is not None
                and problem.contexts[i].actions[j].max_work <= problem.cap)} for i in g.rows]
            } for g in impossible])
        arithmetic.event("returned_no_common_action", result=result)
        result["arithmetic"] = arithmetic.snapshot()
        return result
    groups, free, fixed_a, fixed_e, a0, e0, e_min = aggregate(problem, arithmetic)
    q = {g.ordinal: Fraction(g.allowed[0]) for g in problem.groups if len(g.allowed) == 1}
    q.update({v["ordinal"]: v["q_external_minimum"] for v in free})
    result.update(groups=groups, free_coefficients=free, A_fixed=fixed_a, E_fixed=fixed_e,
                  A0=a0, E0=e0, E_minimum=e_min)
    arithmetic.event("reduction_before_feasibility_decision", result=result)
    if arithmetic.cmp(e_min, problem.budget) > 0:
        witness = evaluate_rows(problem, q, arithmetic)
        result.update(status="infeasible_moment_budget", risk_minimizing_policy=witness,
                      infeasibility_gap=arithmetic.sub(e_min, problem.budget))
        arithmetic.event("returned_exact_infeasibility_witness", result=result)
        if arithmetic.cmp(witness["E"], e_min) != 0:
            raise AssertionError("Risk-minimum witness does not reconstruct its lower bound")
        result["arithmetic"] = arithmetic.snapshot()
        return result
    slack = arithmetic.sub(problem.budget, e_min)
    moves = []
    for variable in free:
        sign = variable["b_sign"]
        if sign == 0:
            continue
        capacity = arithmetic.mul(Fraction(sign), variable["b"])
        benefit = arithmetic.mul(Fraction(-sign), variable["a"])
        if arithmetic.cmp(benefit, ZERO) > 0:
            moves.append({"ordinal": variable["ordinal"], "capacity": capacity,
                          "benefit": benefit, "sign": sign,
                          "ratio": arithmetic.div(benefit, capacity)})

    def compare(left, right):
        lhs = arithmetic.mul(left["benefit"], right["capacity"])
        rhs = arithmetic.mul(right["benefit"], left["capacity"])
        order = arithmetic.cmp(lhs, rhs)
        return -order if order else (left["ordinal"] > right["ordinal"]) - (left["ordinal"] < right["ordinal"])

    moves.sort(key=cmp_to_key(compare))
    remaining, multiplier, marginal = slack, ZERO, None
    allocations, stopped = [], False
    for move in moves:
        if stopped:
            t = ZERO
        elif arithmetic.cmp(remaining, move["capacity"]) >= 0:
            t = ONE
            remaining = arithmetic.sub(remaining, move["capacity"])
        else:
            t = arithmetic.div(remaining, move["capacity"])
            remaining, multiplier, marginal, stopped = ZERO, move["ratio"], move["ordinal"], True
        q[move["ordinal"]] = arithmetic.add(q[move["ordinal"]], arithmetic.mul(Fraction(move["sign"]), t))
        allocations.append({**move, "t": t, "query_probability": q[move["ordinal"]]})
    policy = evaluate_rows(problem, q, arithmetic)
    reduced, dual_terms = [], []
    for variable in free:
        r = arithmetic.add(variable["a"], arithmetic.mul(multiplier, variable["b"]))
        sign = arithmetic.cmp(r, ZERO)
        reduced.append({"ordinal": variable["ordinal"], "reduced_cost": r,
                        "sign": sign, "query_probability": q[variable["ordinal"]]})
        dual_terms.append(r if sign < 0 else ZERO)
    dual = arithmetic.add(arithmetic.sub(a0, arithmetic.mul(multiplier,
        arithmetic.sub(problem.budget, e0))), arithmetic.total(dual_terms))
    complementarity = arithmetic.mul(multiplier, arithmetic.sub(policy["E"], problem.budget))
    result.update(status="optimal", policy=policy, query_probability_by_group=q,
                  external_minimum_slack=slack, unused_slack=remaining,
                  ordered_positive_moves=allocations, multiplier=multiplier,
                  marginal_group=marginal, reduced_costs=reduced, dual_A=dual,
                  complementarity=complementarity,
                  fractional_group_count=sum(ZERO < value < ONE for value in q.values()))
    # The complete candidate is durable in a recording caller before any final consistency assertion.
    arithmetic.event("constructed_primal_dual_before_assert", result=result)
    if policy["E"] > problem.budget or policy["maximum_possible_work"] > problem.cap:
        raise AssertionError("Constructed policy violates a complete-path constraint")
    if policy["A"] <= 0 or policy["E"] <= 0 or multiplier < 0:
        raise AssertionError("The moment or dual domain was violated")
    if dual != policy["A"] or complementarity != 0 or result["fractional_group_count"] > 1:
        raise AssertionError("Exact primal/dual witness is inconsistent")
    for row in reduced:
        if (row["sign"] > 0 and row["query_probability"] != ZERO) or (
                row["sign"] < 0 and row["query_probability"] != ONE):
            raise AssertionError("Exact reduced-cost sign is inconsistent")
    result["arithmetic"] = arithmetic.snapshot()
    return result
