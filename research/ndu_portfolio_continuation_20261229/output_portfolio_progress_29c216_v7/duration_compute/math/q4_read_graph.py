"""Verify saved primitive operands/outputs/JVPs, without calling build_graph."""
from fractions import Fraction
import q4_read_exact as R

F = Fraction
Z, O, H, P = F(0), F(1), F(1, 4), F(1, 2000)
Z3, Z4 = (Z, Z, Z), (Z, Z, Z, Z)
Z34 = (Z4, Z4, Z4)
SIGNS = (1, -1, 1, -1)
RAW = ((F(1, 4),) * 4, (F(1, 2), F(1, 4), F(1, 2), F(1, 4)))
ATOMS = ((0, 0, 0, 0), (1, 0, 1, 0), (0, 1, 0, 1), (1, 1, 1, 1))
INPUT_SHA = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"
COUNTS = {"requests": 2, "nodes": 564, "actions": 814, "stop_actions": 564,
          "reset_actions": 146, "flow_actions": 104, "atoms": 416, "nonstop_edges": 562,
          "own_reachable_nodes": 28, "own_stop_actions": 20, "own_reset_actions": 2,
          "own_flow_actions": 6, "own_atoms": 24}


def clock(n):
    return {"elapsed": (2 - n) * H, "remaining": n * H, "flow_count": 2 - n,
            "elapsed_jvp": Z3, "remaining_jvp": Z3}


def choice(history):
    if R.same(history, ()): return "A"
    if R.same(history, (("flow", "A", 0),)): return "B"
    if R.same(history, (("flow", "A", 3),)): return "reset"
    if R.same(history, (("flow", "A", 3), ("reset",))): return "B"
    return "stop"


def verify(graph, theta):
    R.fields(graph, ("schema", "operator_id", "mathematical_contract_git", "positivity_theory_git",
        "fixed_inputs_sha256", "jvp_convention", "reference_model_only", "coordinates", "directions",
        "parameters", "h", "rho", "gamma", "beta_primary", "beta_control", "price", "initial_n",
        "initial_k", "initial_budget", "root_aggregation", "requests", "node_order", "nodes",
        "fixed_own_policy", "counts", "per_request_counts", "graph_build_scope", "risk_values_computed",
        "reverse_computed"), "graph")
    for key, value in {"schema": "ndu.four-coordinate.physical-history-graph.v1",
        "operator_id": "ndu.output-control.finite-h-fuel.Gplus-gamma.fixed-mu.v1",
        "mathematical_contract_git": "c76f2cf94c78097c98bd444b81e77aac9eee6761",
        "positivity_theory_git": "115b006ff244a1fc960443049a5fc3444a7d87e8",
        "fixed_inputs_sha256": INPUT_SHA,
        "jvp_convention": "total shared-theta derivatives at fixed history; direction-major",
        "reference_model_only": True, "coordinates": ("T", "I", "A", "V"),
        "directions": ("theta1", "theta2", "theta3"), "parameters": {"shared_theta": theta},
        "h": H, "rho": O, "gamma": F(4, 5), "beta_primary": F(1, 2), "beta_control": Z,
        "price": P, "initial_n": 2, "initial_k": 1, "initial_budget": 8,
        "root_aggregation": "fixed_external_expectation", "counts": COUNTS,
        "graph_build_scope": "complete history tree; no equal-value merge",
        "risk_values_computed": False, "reverse_computed": False}.items():
        R.equal(graph[key], value, "graph." + key)
    R.need(type(theta) in (list, tuple) and len(theta) == 3
           and all(type(t) is F and -1 <= t <= 1 for t in theta), "THETA", "graph")
    nodes = graph["nodes"]
    R.need(type(nodes) is dict and len(nodes) == 564, "FULL_NODE_INVENTORY", "graph")
    seen, expected_requests, expected_choices = [], [], {}

    def visit(row, key, history, parent, n, k, b, z, dz, raw, draw):
        R.need(key in nodes and key not in seen and b >= 1, "HISTORY_TOPOLOGY", key)
        seen.append(key)
        kept = nodes[key]
        request = "x" + str(row)
        origin = tuple(RAW[row][m] + theta[0] * F(SIGNS[m], 32) for m in range(4))
        dorigin = (tuple(F(s, 32) for s in SIGNS), Z4, Z4)
        labels = ("stop",) + (("reset",) if k else ()) + (("A", "B") if n else ())
        fixed = choice(history)
        expected_choices[key] = fixed
        base = {"id": key, "request_id": request, "request_index": row, "parameter_ref": "shared_theta",
                "parent": parent, "history": history, "n": n, "k": k, "b": b, "rank": 2 * n + k,
                "clock": clock(n), "reset_count": 1 - k, "origin_id": request + "/origin",
                "origin": origin, "dorigin": dorigin, "z": z, "dz": dz, "raw": raw, "draw": draw,
                "spent_resource_units": 8 - b, "paid_undiscounted_fees": (8 - b) * P,
                "legal_labels": labels, "fixed_own_choice": fixed,
                "visible_state": {"request_id": request, "history": history, "n": n, "k": k,
                                  "b": b, "clock": clock(n), "z": z, "raw": raw, "origin": origin,
                                  "legal_labels": labels}}
        R.fields(kept, tuple(base) + ("actions",), key)
        for field, val in base.items(): R.equal(kept[field], val, key + "." + field)
        actions = [{"id": key + "::stop", "label": "stop", "kind": "stop",
                    "quality": -1 + sum(raw, Z) / 4,
                    "dquality": tuple(sum(d, Z) / 4 for d in draw),
                    "stop_fee": P, "dstop_fee": Z3, "resource_units": 1, "budget_after": b - 1,
                    "clock_after": clock(n), "child": None}]
        if k:
            child = key + "/reset"
            reset = {"id": key + "::reset", "label": "reset", "kind": "reset", "child": child,
                     "reset_fee": P, "dreset_fee": Z3, "resource_units": 1, "discount": O,
                     "n_after": n, "k_after": k - 1, "budget_after": b - 1, "clock_after": clock(n),
                     "origin_id": request + "/origin", "z_before": z, "dz_before": dz,
                     "z_after": origin, "dz_after": dorigin, "raw_before": raw, "draw_before": draw,
                     "raw_after": raw, "draw_after": draw, "parameter_ref": "shared_theta"}
            actions.append(reset)
            visit(row, child, history + (("reset",),),
                  {"node": key, "action": reset["id"], "kind": "reset", "atom_index": None},
                  n, k - 1, b - 1, origin, dorigin, raw, draw)
        if n:
            for label, indices, basealpha, sign in (
                    ("A", (0, 2), (F(3, 8), F(1, 8), F(3, 8), F(1, 8)), SIGNS),
                    ("B", (1, 3), (F(1, 8), F(3, 8), F(1, 8), F(3, 8)), tuple(-s for s in SIGNS))):
                alpha = tuple(basealpha[m] + theta[2] * F(sign[m], 32) for m in range(4))
                dalpha = (Z4, Z4, tuple(F(s, 32) for s in sign))
                t = F(1, 4) + (z[indices[0]] + z[indices[1]]) / 4 + theta[1] / 32
                dt = tuple((dz[j][indices[0]] + dz[j][indices[1]]) / 4 + (F(1, 32) if j == 1 else Z) for j in range(3))
                p = (F(1, 8) + t / 4, F(3, 8) - t / 4, F(3, 8) - t / 4, F(1, 8) + t / 4)
                dp = tuple((d / 4, -d / 4, -d / 4, d / 4) for d in dt)
                flow = {"id": key + "::" + label, "label": label, "kind": "flow", "discount": F(4, 5),
                        "pre_fee": P, "dpre_fee": Z3, "pre_resource_units": 1, "budget_after_pre": b - 1,
                        "time_increment": H, "dtime_increment": Z3, "alpha": alpha, "dalpha": dalpha,
                        "selected_coordinates": indices, "mixture_parameter": t, "mixture_jvp": dt,
                        "p": p, "p_jvp": dp, "law_kind": "physical_joint_conditional_law",
                        "law_input": {"z": z, "dz": dz, "theta2": theta[1], "theta2_jvp": (Z, O, Z)},
                        "physical_input": {"z": z, "dz": dz, "alpha": alpha, "dalpha": dalpha},
                        "parameter_ref": "shared_theta"}
                atoms = []
                for i, bits in enumerate(ATOMS):
                    child = key + "/" + label + "/e" + str(i)
                    post = 2 if i == 3 else 1
                    zz = tuple(z[m] + alpha[m] * (F(bits[m]) - z[m]) for m in range(4))
                    dd = tuple(tuple(dz[j][m] + dalpha[j][m] * (F(bits[m]) - z[m])
                                     - alpha[m] * dz[j][m] for m in range(4)) for j in range(3))
                    atom = {"id": "e" + str(i), "index": i, "bits": bits, "p": p[i],
                            "dp": tuple(dp[j][i] for j in range(3)), "post_fee": post * P, "dpost_fee": Z3,
                            "post_resource_units": post, "budget_after": b - 1 - post,
                            "n_after": n - 1, "k_after": k, "clock_after": clock(n - 1), "child": child,
                            "physical_output": {"z": zz, "dz": dd, "raw": zz, "draw": dd}}
                    atoms.append(atom)
                    visit(row, child, history + (("flow", label, i),),
                          {"node": key, "action": flow["id"], "kind": "flow", "atom_index": i},
                          n - 1, k, b - 1 - post, zz, dd, zz, dd)
                flow["atoms"] = tuple(atoms)
                actions.append(flow)
        R.equal(kept["actions"], tuple(actions), key + ".complete_actions")

    for row in range(2):
        req = "x" + str(row)
        origin = tuple(RAW[row][m] + theta[0] * F(SIGNS[m], 32) for m in range(4))
        dorigin = (tuple(F(s, 32) for s in SIGNS), Z4, Z4)
        expected_requests.append({"id": req, "index": row, "mu": F(1, 2), "dmu": Z3,
            "parameter_ref": "shared_theta", "raw0": RAW[row], "draw0": Z34,
            "origin_id": req + "/origin", "origin": origin, "dorigin": dorigin,
            "root": req + "/root", "setup_fee": Z, "dsetup_fee": Z3, "setup_resource_units": 0})
        visit(row, req + "/root", (), None, 2, 1, 8, origin, dorigin, RAW[row], Z34)
    R.equal(graph["requests"], tuple(expected_requests), "graph.requests")
    R.need(set(seen) == set(nodes) and len(seen) == 564, "NO_OMITTED_HISTORY", "graph")
    R.equal(graph["node_order"], tuple(seen), "graph.full_preorder")
    reach = []
    def follow(key):
        reach.append(key)
        a = next(x for x in nodes[key]["actions"] if x["label"] == expected_choices[key])
        if a["kind"] == "reset": follow(a["child"])
        elif a["kind"] == "flow":
            for atom in a["atoms"]: follow(atom["child"])
    for r in expected_requests: follow(r["root"])
    R.need(len(reach) == len(set(reach)) == 28, "OWN_REACHABLE_HISTORY", "graph")
    R.equal(graph["fixed_own_policy"], {"id": "registered_history_policy_c76f_Q4", "choices": expected_choices,
        "reachable_nodes": tuple(reach), "visibility": "past history only; no value/quality lookup"}, "graph.policy")
    per = {k: v // 2 for k, v in COUNTS.items() if k != "requests"}
    R.equal(graph["per_request_counts"], tuple({"request_id": "x" + str(i), "counts": per} for i in range(2)), "graph.per_request")
    return tuple(sorted(seen, key=lambda k: (nodes[k]["rank"], seen.index(k))))
