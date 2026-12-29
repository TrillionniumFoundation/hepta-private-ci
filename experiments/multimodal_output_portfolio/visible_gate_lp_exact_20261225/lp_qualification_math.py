"""Independent complete-row witnesses and the fixed vertex/large-case qualification."""
from fractions import Fraction as F
from lp_arithmetic import Arithmetic
from lp_fixtures import small_cases, large_case
from lp_solver import solve
from lp_vertex_oracle import enumerate_vertices


def f(pair): return F(pair[0], pair[1])


def verify_witness(raw, result):
    """Reconstruct both moments and the dual from raw rows, without the greedy reduction."""
    policy_rows = result["policy"]["rows"]
    raw_rows = raw["contexts"]
    q_by_visible, reconstructed_a, reconstructed_e, maximum_work = {}, F(0), F(0), 0
    checks = {"row_count": len(policy_rows) == len(raw_rows)}
    group_data = {}
    for index, (row, returned) in enumerate(zip(raw_rows, policy_rows)):
        q, weight = returned["query_probability"], f(row["weight"])
        visible = tuple(f(x) for x in row["visible"])
        checks["row_identity_"+str(index)] = returned["row"] == index and returned["id"] == row["id"]
        checks["row_box_"+str(index)] = F(0) <= q <= F(1)
        checks["visible_policy_"+str(index)] = visible not in q_by_visible or q_by_visible[visible] == q
        q_by_visible[visible] = q
        conditional_a, conditional_e, support = F(0), F(0), []
        group = group_data.setdefault(visible, {"q": q, "rows": [], "ordinal": len(group_data),
                                               "allowed": {"stop", "query"}})
        checks["row_group_"+str(index)] = returned["group"] == group["ordinal"]
        group["rows"].append(row)
        group["allowed"] &= {name for name, action in row["actions"].items() if action["max_work"] <= raw["cap"]}
        for name, probability in (("stop", 1-q), ("query", q)):
            if probability == 0:
                continue
            action = row["actions"].get(name)
            checks["legal_"+str(index)+"_"+name] = action is not None and action["max_work"] <= raw["cap"]
            if action is None:
                continue
            conditional_a += probability*f(action["ndu"])
            conditional_e += probability*f(action["external"])
            maximum_work = max(maximum_work, action["max_work"])
            support.append({"action": 0 if name == "stop" else 1,
                            "probability": probability, "max_work": action["max_work"]})
        reconstructed_a += weight*conditional_a
        reconstructed_e += weight*conditional_e
        checks["conditional_"+str(index)] = (returned["conditional_A"] == conditional_a
            and returned["conditional_E"] == conditional_e and returned["weight"] == weight)
        checks["support_"+str(index)] = returned["possible_action_support"] == support
    fixed_a, fixed_e, a0, e0, reduced_terms = F(0), F(0), F(0), F(0), []
    multiplier = result["multiplier"]
    for ordinal, group in enumerate(group_data.values()):
        checks["group_probability_"+str(ordinal)] = result["query_probability_by_group"].get(ordinal) == group["q"]
        moments = {}
        for name in group["allowed"]:
            moments[name] = (sum(f(r["weight"])*f(r["actions"][name]["ndu"]) for r in group["rows"]),
                             sum(f(r["weight"])*f(r["actions"][name]["external"]) for r in group["rows"]))
        if len(moments) == 1:
            name = next(iter(moments))
            fixed_a += moments[name][0]; fixed_e += moments[name][1]
            checks["forced_"+str(ordinal)] = group["q"] == F(name == "query")
        else:
            sa, se = moments["stop"]; qa, qe = moments["query"]
            a0 += sa; e0 += se
            reduced = qa-sa+multiplier*(qe-se)
            reduced_terms.append(min(F(0), reduced))
            checks["reduced_"+str(ordinal)] = (reduced == 0 or
                (reduced > 0 and group["q"] == 0) or (reduced < 0 and group["q"] == 1))
    a0 += fixed_a; e0 += fixed_e
    budget = f(raw["budget"])
    dual = a0+multiplier*(e0-budget)+sum(reduced_terms)
    checks.update(positive=reconstructed_a > 0 and reconstructed_e > 0,
        external_feasible=reconstructed_e <= budget,
        work_cap=maximum_work <= raw["cap"], work_reconstructed=maximum_work == result["policy"]["maximum_possible_work"],
        primal_reconstructed=reconstructed_a == result["policy"]["A"] and reconstructed_e == result["policy"]["E"],
        fixed_constants=fixed_a == result["A_fixed"] and fixed_e == result["E_fixed"],
        multiplier_nonnegative=multiplier >= 0,
        exact_primal_dual=dual == reconstructed_a == result["dual_A"],
        complementary=multiplier*(reconstructed_e-budget) == 0,
        at_most_one_fraction=sum(0 < q < 1 for q in q_by_visible.values()) <= 1)
    checks["complete_group_probability_mapping"] = len(result["query_probability_by_group"]) == len(group_data)
    return {"checks": checks, "A": reconstructed_a, "E": reconstructed_e,
            "dual_A": dual, "maximum_possible_work": maximum_work,
            "fixed_A": fixed_a, "fixed_E": fixed_e}


def run(store, deadline, ledgers):
    summaries = []
    for name, raw in small_cases():
        store.raw(name+".input.json", raw)
        arithmetic = Arithmetic(deadline=deadline, emit=lambda event, n=name: store.event({"case": n, **event}))
        ledgers.append(arithmetic)
        result = solve(raw, arithmetic)
        store.save(name+".returned.json", result)
        store.event({"case": name, "stage": "before_independent_vertex_oracle"})
        oracle = enumerate_vertices(raw)
        store.save(name+".vertex_oracle.json", oracle)
        comparison = {"case": name, "status_equal": result["status"] == oracle["status"],
                      "vertex_attempts": oracle["vertex_attempts"]}
        if result["status"] == "optimal":
            checks = verify_witness(raw, result)
            store.save(name+".witness_checks.json", checks)
            comparison.update(exact_optimum_equal=result["policy"]["A"] == oracle["minimum_A"],
                              all_witness_checks=all(checks["checks"].values()))
        elif result["status"] == "infeasible_moment_budget":
            comparison["exact_risk_minimum_equal"] = result["E_minimum"] == oracle["minimum_E"]
        if name == "rare_positive_gate_keeps_work_support":
            comparison["tiny_positive_support_retained"] = (result["policy"]["maximum_possible_work"] == 40
                and result["policy"]["rows"][0]["query_probability"] == F(1, 2**128))
        store.event({"stage": "small_case_before_assert", **comparison})
        if not all(v for k, v in comparison.items() if k not in ("case", "vertex_attempts")):
            raise AssertionError("Exact LP disagrees with an independent complete vertex or row witness")
        summaries.append(comparison)
    raw, expected = large_case()
    store.raw("large128.input.json", raw); store.save("large128.expected.json", expected)
    arithmetic = Arithmetic(deadline=deadline, emit=lambda event: store.event({"case": "large128", **event}))
    ledgers.append(arithmetic)
    result = solve(raw, arithmetic)
    store.save("large128.returned.json", result)
    checks = verify_witness(raw, result)
    checks["checks"].update(exact_declared_q=[r["query_probability"] for r in result["policy"]["rows"]] == expected["query_probabilities"],
        exact_declared_multiplier=result["multiplier"] == expected["multiplier"],
        one_fraction=result["fractional_group_count"] == 1,
        exact_declared_budget=f(raw["budget"]) == expected["budget"] == result["policy"]["E"],
        exact_declared_A=result["policy"]["A"] == expected["minimum_A"])
    store.save("large128.witness_checks.json", checks)
    store.event({"stage": "large_case_before_assert", "checks": checks})
    if not all(checks["checks"].values()):
        raise AssertionError("The fixed 128-group primal/dual construction failed")
    return {"small_cases": summaries, "large_cases": 1,
            "large_free_groups": 128, "large_exact_primal_dual": True}
