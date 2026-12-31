"""Finite-DAG control producer: recursive Bellman and complete own-policy tables.

No experiment runs at import. The fixture has 41 states, 60 action slots,
81 complete policies and 450 point-kernel calls if every table completes.
These are source-derived counts, not an execution claim.
"""
from fractions import Fraction as F
from itertools import product

from as2_exact import interval, require, wire
from gplus_kernel import KernelBudget, enclose
from case_input import INPUT_SHA256, TARGET


def ends(row):
    return F(*map(int, row["lower"])), F(*map(int, row["upper"]))


def ordered_nodes(case):
    return sorted(case["nodes"], key=lambda key: (
        case["nodes"][key]["n"], case["nodes"][key]["k"], key))


def choices_in_order(case):
    keys = sorted(case["nodes"])
    menus = [[a["id"] for a in case["nodes"][key]["actions"]] for key in keys]
    for chosen in product(*menus):
        yield dict(zip(keys, chosen))


def evaluate(case, budget, evaluation_id, policy=None):
    nodes, memo = case["nodes"], {}
    mode = "OPTIMAL" if policy is None else "OWN_POLICY"
    if policy is not None:
        require(set(policy) == set(nodes), "Complete policy map")
    def visit(key):
        if key in memo:
            return ends(memo[key]["value"])
        node, rows = nodes[key], []
        for action in node["actions"]:
            kind = action["kind"]
            risk = None
            if kind == "stop":
                lo = hi = node["quality"] - action["fee"]
                part = {"quality": wire(node["quality"]), "stop_fee": wire(action["fee"])}
            elif kind == "reset":
                child_lo, child_hi = visit(action["child"])
                lo, hi = child_lo - action["fee"], child_hi - action["fee"]
                part = {"child": action["child"], "child_value": interval(child_lo, child_hi),
                        "reset_fee": wire(action["fee"]), "discount": wire(F(1))}
            else:
                probabilities, boxes, atoms = [], [], []
                for atom in action["atoms"]:
                    child_lo, child_hi = visit(atom["child"])
                    net_lo, net_hi = child_lo - atom["post_fee"], child_hi - atom["post_fee"]
                    probabilities.append(atom["p"])
                    boxes.append((net_lo, net_hi))
                    atoms.append({"id": atom["id"], "child": atom["child"],
                                  "child_value": interval(child_lo, child_hi),
                                  "post_fee": wire(atom["post_fee"]),
                                  "net_child": interval(net_lo, net_hi)})
                risk = enclose(probabilities, boxes, case["h"], case["beta"], budget,
                               row_id=evaluation_id + "/" + key + "/" + action["id"])
                risk_lo, risk_hi = ends(risk["value"])
                lo = -action["pre_fee"] + case["gamma"] * risk_lo
                hi = -action["pre_fee"] + case["gamma"] * risk_hi
                part = {"atoms": atoms, "pre_fee": wire(action["pre_fee"]),
                        "gamma": wire(case["gamma"])}
            rows.append({"id": action["id"], "kind": kind, "decomposition": part,
                         "risk": risk, "value": interval(lo, hi)})
        lower = max(ends(row["value"])[0] for row in rows)
        upper = max(ends(row["value"])[1] for row in rows)
        if policy is None:
            selected = next(row["id"] for row in rows if ends(row["value"])[0] == lower)
            value = interval(lower, upper)
        else:
            selected = policy[key]
            matching = [row for row in rows if row["id"] == selected]
            require(len(matching) == 1, "Policy selects one legal action")
            value = matching[0]["value"]
        memo[key] = {"node_id": key, "actions": rows, "chosen_action": selected,
                     "envelope": interval(lower, upper), "value": value}
        return ends(value)
    for key in ordered_nodes(case):
        visit(key)
    lower = upper = F(0)
    for request in case["requests"]:
        lo, hi = visit(request["root"])
        lower += request["weight"] * (lo - request["setup_fee"])
        upper += request["weight"] * (hi - request["setup_fee"])
    return {"evaluation_id": evaluation_id, "mode": mode, "policy": policy,
            "nodes": [memo[key] for key in ordered_nodes(case)],
            "initial": interval(lower, upper)}


def solve(case, original_case, tolerance):
    flows = sum(a["kind"] == "flow" for node in case["nodes"].values() for a in node["actions"])
    expected_rows = 2 * flows * (case["policy_count"] + 1)
    budget = KernelBudget(max(1, expected_rows))
    optimal = evaluate(case, budget, case["id"] + "/OPT")
    policies = []
    for number, policy in enumerate(choices_in_order(case)):
        policies.append(evaluate(case, budget, case["id"] + "/P" + str(number).zfill(3), policy))
    require(len(policies) == case["policy_count"], "Complete policy product evaluated")
    require(budget.counts["cases_started"] == budget.counts["cases_completed"] == expected_rows,
            "All endpoint point calls completed")
    optimal_map = {row["node_id"]: row for row in optimal["nodes"]}
    policy_maps = [{row["node_id"]: row for row in table["nodes"]} for table in policies]
    intersections = []
    for key in ordered_nodes(case):
        bellman_lo, bellman_hi = ends(optimal_map[key]["value"])
        oracle_lo = max(ends(table[key]["value"])[0] for table in policy_maps)
        oracle_hi = max(ends(table[key]["value"])[1] for table in policy_maps)
        lo, hi = max(bellman_lo, oracle_lo), min(bellman_hi, oracle_hi)
        require(lo <= hi, "Bellman and complete policy envelopes have nonempty intersection")
        intersections.append({"node_id": key, "bellman": interval(bellman_lo, bellman_hi),
                              "enumeration": interval(oracle_lo, oracle_hi),
                              "intersection": interval(lo, hi)})
    best_lower = max(ends(table["initial"])[0] for table in policies)
    chosen = next(i for i, table in enumerate(policies) if ends(table["initial"])[0] == best_lower)
    own = policies[chosen]["initial"]
    _, upper = ends(optimal["initial"])
    gap = upper - best_lower
    require(gap >= 0, "Feasible own lower cannot exceed valid optimal upper")
    return {"schema": "ndu.gplus.finite-control.case-result.v1",
            "target_identity": TARGET, "source_input_sha256": INPUT_SHA256,
            "case_id": case["id"], "original_case": original_case,
            "optimal": optimal, "policies": policies, "policy_count": len(policies),
            "selected_policy_index": chosen, "selected_own": own,
            "optimal_initial": optimal["initial"], "conditional_gap_upper": wire(gap),
            "tolerance": wire(tolerance),
            "status": "TOLERANCE_MET" if gap <= tolerance else "BUDGET_HOLD",
            "node_oracle_intersections": intersections,
            "arithmetic": budget.record(),
            "scope": "Finite table policies only; no shared neural actor or training assertion"}
