"""Independent saved control verification.

No finite_control, gplus_kernel, as2 module or root constructor is imported.
The shared case_input module validates only the fixed input/graph contract.
Every value relation below is rebuilt in rank order from complete saved rows.
"""
from fractions import Fraction as F
from itertools import product
import asr_exact as E
from verify_gplus import verify_interval
from case_input import INPUT_SHA256, TARGET

CASE_FIELDS = ("schema", "target_identity", "source_input_sha256", "case_id", "original_case",
               "optimal", "policies", "policy_count", "selected_policy_index", "selected_own",
               "optimal_initial", "conditional_gap_upper", "tolerance", "status",
               "node_oracle_intersections", "arithmetic", "scope")
STAT_KEYS = ("rows", "prefixes", "coordinate_relations", "root_pairs", "tables", "nodes", "actions")


def identical(left, right, path):
    E.need(E.same(left, right), "EXACT_JOIN", path, "Complete type-aware saved relationship")


def order(case):
    return sorted(case["nodes"], key=lambda key: (
        case["nodes"][key]["n"], case["nodes"][key]["k"], key))


def add_stats(target, extra):
    for key in STAT_KEYS:
        target[key] += extra.get(key, 0)


def verify_table(table, case, evaluation_id, policy):
    path = evaluation_id
    E.fields(table, ("evaluation_id", "mode", "policy", "nodes", "initial"), path)
    identical(table["evaluation_id"], evaluation_id, path)
    identical(table["mode"], "OPTIMAL" if policy is None else "OWN_POLICY", path)
    identical(table["policy"], policy, path)
    keys = order(case)
    E.need(type(table["nodes"]) is list and len(table["nodes"]) == len(keys),
           "NODE_INVENTORY", path, "Every state, not just selected-policy reachable states")
    values, stats = {}, {key: 0 for key in STAT_KEYS}
    stats["tables"] = 1
    for key, saved in zip(keys, table["nodes"]):
        here = path + "/" + key
        node = case["nodes"][key]
        E.fields(saved, ("node_id", "actions", "chosen_action", "envelope", "value"), here)
        identical(saved["node_id"], key, here)
        E.need(type(saved["actions"]) is list and len(saved["actions"]) == len(node["actions"]),
               "ACTION_INVENTORY", here, "All and only legal Stop/Flow/Reset options")
        validated = []
        for action, kept in zip(node["actions"], saved["actions"]):
            where = here + "/" + action["id"]
            E.fields(kept, ("id", "kind", "decomposition", "risk", "value"), where)
            identical(kept["id"], action["id"], where)
            identical(kept["kind"], action["kind"], where)
            kind = action["kind"]
            if kind == "stop":
                lo = hi = E.sub(node["quality"], action["fee"], where)
                part = {"quality": E.wire(node["quality"], where),
                        "stop_fee": E.wire(action["fee"], where)}
                E.need(kept["risk"] is None, "STOP_NO_RISK", where, "No fictitious flow or discount")
            elif kind == "reset":
                E.need(action["child"] in values, "RESET_ORDER", where, "Strictly lower fuel already verified")
                child_lo, child_hi = values[action["child"]]
                lo, hi = E.sub(child_lo, action["fee"], where), E.sub(child_hi, action["fee"], where)
                part = {"child": action["child"], "child_value": E.interval(child_lo, child_hi, where),
                        "reset_fee": E.wire(action["fee"], where), "discount": E.wire(F(1), where)}
                E.need(kept["risk"] is None, "RESET_NO_RISK", where, "Exact undiscounted one-time reset fee")
            else:
                probabilities, boxes, atoms = [], [], []
                for atom in action["atoms"]:
                    E.need(atom["child"] in values, "FLOW_ORDER", where, "Strictly lower time layer")
                    child_lo, child_hi = values[atom["child"]]
                    lo_i = E.sub(child_lo, atom["post_fee"], where)
                    hi_i = E.sub(child_hi, atom["post_fee"], where)
                    probabilities.append(atom["p"])
                    boxes.append((lo_i, hi_i))
                    atoms.append({"id": atom["id"], "child": atom["child"],
                                  "child_value": E.interval(child_lo, child_hi, where),
                                  "post_fee": E.wire(atom["post_fee"], where),
                                  "net_child": E.interval(lo_i, hi_i, where)})
                checked = verify_interval(kept["risk"], probabilities, boxes, case["h"], case["beta"],
                                          row_id=where)
                add_stats(stats, checked)
                lo = E.sub(E.mul(case["gamma"], checked["lower"], where), action["pre_fee"], where)
                hi = E.sub(E.mul(case["gamma"], checked["upper"], where), action["pre_fee"], where)
                part = {"atoms": atoms, "pre_fee": E.wire(action["pre_fee"], where),
                        "gamma": E.wire(case["gamma"], where)}
            identical(kept["decomposition"], part, where + ".decomposition")
            identical(kept["value"], E.interval(lo, hi, where), where + ".value")
            validated.append((action["id"], lo, hi))
            stats["actions"] += 1
        low, high = max(x[1] for x in validated), max(x[2] for x in validated)
        identical(saved["envelope"], E.interval(low, high, here), here + ".all_action_envelope")
        if policy is None:
            choice = next(x[0] for x in validated if x[1] == low)
            answer = (low, high)
        else:
            choice = policy[key]
            alternatives = [(a, b) for aid, a, b in validated if aid == choice]
            E.need(len(alternatives) == 1, "LEGAL_POLICY", here, "Complete legal fixed table")
            answer = alternatives[0]
        identical(saved["chosen_action"], choice, here)
        identical(saved["value"], E.interval(*answer, here), here + ".own_or_optimal")
        values[key] = answer
        stats["nodes"] += 1
    lo = hi = F(0)
    for request in case["requests"]:
        left, right = values[request["root"]]
        lo = E.add(lo, E.mul(request["weight"], E.sub(left, request["setup_fee"], path), path), path)
        hi = E.add(hi, E.mul(request["weight"], E.sub(right, request["setup_fee"], path), path), path)
    identical(table["initial"], E.interval(lo, hi, path), path + ".fixed_external_mu")
    return values, (lo, hi), stats


def check_counters(saved, actual, row_limit, path):
    E.fields(saved, ("counts", "caps", "high_water", "counter_scope", "fraction_bits",
                     "root_intermediate_bits", "new_parent_actual_inherited"), path)
    caps = {"cases_started": row_limit, "cases_completed": row_limit,
            "prefix_candidates": 16 * row_limit, "coordinate_checks": 256 * row_limit,
            "root_constructions": row_limit, "fraction_operations": 16384 * row_limit,
            "comparisons": 2048 * row_limit}
    identical(saved["caps"], caps, path)
    E.fields(saved["counts"], caps, path)
    for name, cap in caps.items():
        E.integer(saved["counts"][name], 0, cap, path + "." + name)
    for name, expected in (("cases_started", actual["rows"]), ("cases_completed", actual["rows"]),
                           ("prefix_candidates", actual["prefixes"]),
                           ("coordinate_checks", actual["coordinate_relations"]),
                           ("root_constructions", actual["root_pairs"])):
        identical(saved["counts"][name], expected, path + "." + name)
    E.fields(saved["high_water"], ("numerator_bits", "denominator_bits", "root_integer_bits"), path)
    for name, cap in (("numerator_bits", 8192), ("denominator_bits", 8192), ("root_integer_bits", 32768)):
        E.integer(saved["high_water"][name], 0, cap, path + "." + name)
    identical(saved["counter_scope"], "Explicit inherited arithmetic calls only; not Python internals", path)
    identical(saved["fraction_bits"], 8192, path)
    identical(saved["root_intermediate_bits"], 32768, path)
    identical(saved["new_parent_actual_inherited"], False, path)


def verify_case(result, case, original_case, tolerance):
    path = case["id"]
    E.fields(result, CASE_FIELDS, path)
    identical(result["schema"], "ndu.gplus.finite-control.case-result.v1", path)
    identical(result["target_identity"], TARGET, path)
    identical(result["source_input_sha256"], INPUT_SHA256, path)
    identical(result["case_id"], case["id"], path)
    identical(result["original_case"], original_case, path + ".original_case")
    stats = {key: 0 for key in STAT_KEYS}
    optimal, optimal_initial, subtotal = verify_table(result["optimal"], case, path + "/OPT", None)
    add_stats(stats, subtotal)
    E.integer(result["policy_count"], case["policy_count"], case["policy_count"], path)
    E.need(type(result["policies"]) is list and len(result["policies"]) == case["policy_count"],
           "POLICY_INVENTORY", path, "All complete deterministic table policies")
    keys = sorted(case["nodes"])
    menus = [[a["id"] for a in case["nodes"][key]["actions"]] for key in keys]
    all_values, initials = [], []
    for number, (selected, saved) in enumerate(zip(product(*menus), result["policies"])):
        policy = dict(zip(keys, selected))
        values, initial, subtotal = verify_table(saved, case, path + "/P" + str(number).zfill(3), policy)
        all_values.append(values)
        initials.append(initial)
        add_stats(stats, subtotal)
    intersections = []
    for key in order(case):
        a, b = optimal[key]
        c = max(values[key][0] for values in all_values)
        d = max(values[key][1] for values in all_values)
        low, high = max(a, c), min(b, d)
        E.need(low <= high, "BELLMAN_ENUMERATION", path + "/" + key,
               "Complete enumeration and all-action Bellman enclose the same finite optimum")
        intersections.append({"node_id": key, "bellman": E.interval(a, b, path),
                              "enumeration": E.interval(c, d, path),
                              "intersection": E.interval(low, high, path)})
    identical(result["node_oracle_intersections"], intersections, path)
    best = max(x[0] for x in initials)
    chosen = next(i for i, x in enumerate(initials) if x[0] == best)
    E.integer(result["selected_policy_index"], chosen, chosen, path)
    identical(result["selected_own"], E.interval(*initials[chosen], path), path)
    identical(result["optimal_initial"], E.interval(*optimal_initial, path), path)
    gap = E.sub(optimal_initial[1], best, path)
    E.need(gap >= 0, "GAP_ORDER", path, "Feasible own lower and optimal upper")
    identical(result["conditional_gap_upper"], E.wire(gap, path), path)
    identical(result["tolerance"], E.wire(tolerance, path), path)
    status = "TOLERANCE_MET" if gap <= tolerance else "BUDGET_HOLD"
    identical(result["status"], status, path)
    identical(result["scope"], "Finite table policies only; no shared neural actor or training assertion", path)
    flow_count = sum(a["kind"] == "flow" for node in case["nodes"].values() for a in node["actions"])
    expected_rows = 2 * flow_count * (case["policy_count"] + 1)
    E.need(stats["rows"] == expected_rows and
           stats["root_pairs"] == (expected_rows if case["beta"] > 0 else 0),
           "COMPLETE_KERNEL_COUNT", path, "Every registered endpoint row, including beta-zero rows")
    check_counters(result["arithmetic"], stats, max(1, expected_rows), path + ".arithmetic")
    return {"case_id": case["id"], "passed": True, "stats": stats,
            "policy_count": case["policy_count"], "status": status,
            "selected_policy_index": chosen, "selected_own": result["selected_own"],
            "optimal_initial": result["optimal_initial"], "conditional_gap_upper": E.wire(gap, path),
            "counter_note": "Root/prefix/coordinate inventory exact; primitive operation counters only range-checked"}
