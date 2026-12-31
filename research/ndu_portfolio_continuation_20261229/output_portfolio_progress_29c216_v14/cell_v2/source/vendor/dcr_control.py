"""Independent complete new-objective equations; no producer imports or roots."""
from fractions import Fraction
import q4_read_exact as R
import verify_gplus as V
import dc_contract as K

F = Fraction
P, CT, H, Z = F(1, 2000), F(1, 1000), F(1, 4), F(0)
ZERO3 = (Z, Z, Z)


def charge(graph, node, action):
    """Independent route: remaining time, historical spent units and atom bits."""
    kind = action["kind"]
    if kind == "stop":
        R.equal(action["budget_after"], node["b"] - 1, "stop.unit")
        R.equal(action["clock_after"], node["clock"], "stop.no_time")
        return {"kind": kind, "compute_units": 1, "compute_fee": P,
                "duration": Z, "time_fee": Z}
    if kind == "reset":
        child = graph["nodes"][action["child"]]
        R.equal(child["spent_resource_units"], node["spent_resource_units"] + 1, "reset.unit")
        R.equal(child["clock"], node["clock"], "reset.no_time")
        R.equal(child["k"], node["k"] - 1, "reset.fuel")
        return {"kind": kind, "compute_units": 1, "compute_fee": P,
                "duration": Z, "time_fee": Z}
    R.equal(action["budget_after_pre"], node["b"] - 1, "flow.pre_unit")
    rows = []
    for atom in action["atoms"]:
        child = graph["nodes"][atom["child"]]
        post = 1 + atom["bits"][0] * atom["bits"][1]
        dt = node["clock"]["remaining"] - child["clock"]["remaining"]
        R.equal(dt, H, "flow.remaining_duration")
        R.equal(child["clock"]["elapsed"] - node["clock"]["elapsed"], dt, "flow.elapsed_duration")
        R.equal(child["spent_resource_units"] - node["spent_resource_units"], 1 + post, "flow.total_units")
        R.equal(child["b"], node["b"] - 1 - post, "flow.budget")
        R.equal(atom["post_resource_units"], post, "flow.atom_compute_units")
        rows.append({"atom_index": atom["index"], "child": atom["child"],
                     "budget_before": node["b"], "budget_after_pre": node["b"] - 1,
                     "budget_after": child["b"], "post_units": post,
                     "post_fee": P * post, "duration": dt})
    return {"kind": kind, "pre_units": 1, "compute_pre_fee": P,
            "duration": H, "time_fee": CT * H, "effective_pre_fee": P + CT * H,
            "post": tuple(rows), "discount": F(1),
            "physical_parent_gamma_metadata_not_used": F(4, 5)}


def ledger(graph, saved):
    R.fields(saved, ("schema", "operator_id", "compute_unit_price", "time_unit_price",
                    "past_fees_subtracted_from_continuation_again",
                    "reference_counters_not_hardware_calibration", "nodes"), "ledger")
    R.equal(saved["schema"], "ndu.q4.duration-compute-ledger.v1", "ledger.schema")
    for k, v in {"operator_id": K.OPERATOR, "compute_unit_price": P, "time_unit_price": CT,
                 "past_fees_subtracted_from_continuation_again": False,
                 "reference_counters_not_hardware_calibration": True}.items():
        R.equal(saved[k], v, "ledger." + k)
    R.need(set(saved["nodes"]) == set(graph["nodes"]), "COMPLETE_LEDGER", "ledger.nodes")
    for key in graph["node_order"]:
        node = graph["nodes"][key]
        used, flows, resets = 0, 0, 0
        for event in node["history"]:
            if event[0] == "reset":
                used += 1; resets += 1
            else:
                R.equal(event[0], "flow", key + ".history")
                used += 2 + (1 if event[2] == 3 else 0); flows += 1
        R.equal(node["b"], 8 - used, key + ".history_budget")
        R.equal(node["n"], 2 - flows, key + ".history_flow")
        R.equal(node["k"], 1 - resets, key + ".history_fuel")
        elapsed, remaining = flows * H, node["clock"]["remaining"]
        R.equal(node["clock"]["elapsed"], elapsed, key + ".history_clock")
        capacity = node["b"] * P + remaining * CT
        expected = {"node": key, "compute_units_paid": used, "compute_fee_paid": used * P,
                    "elapsed": elapsed, "time_fee_paid": elapsed * CT,
                    "total_fee_paid": used * P + elapsed * CT, "remaining_cost_capacity": capacity,
                    "value_domain": (-1 - capacity, Z),
                    "actions": {a["label"]: charge(graph, node, a) for a in node["actions"]}}
        R.equal(saved["nodes"][key], expected, key + ".complete_ledger")


def table(graph, saved, beta, tag, choices=None):
    R.fields(saved, ("schema", "operator_id", "gamma", "compute_unit_price", "time_unit_price",
                    "tag", "beta", "kind", "node_order", "rows", "choices", "root",
                    "fixed_external_mu", "complete_nodes", "complete_action_slots", "own_children_only"), tag)
    nodes = graph["nodes"]
    order = tuple(sorted(graph["node_order"], key=lambda k: (nodes[k]["rank"], graph["node_order"].index(k))))
    expected_header = {"schema": "ndu.q4.duration-compute-values.v1", "operator_id": K.OPERATOR,
        "gamma": F(1), "compute_unit_price": P, "time_unit_price": CT,
        "tag": tag, "beta": beta, "kind": "OPTIMAL_ENCLOSURE" if choices is None else "OWN_POLICY",
        "node_order": order, "fixed_external_mu": (F(1, 2), F(1, 2)),
        "complete_nodes": 564, "complete_action_slots": 814, "own_children_only": choices is not None}
    for name, value in expected_header.items():
        R.equal(saved[name], value, tag + "." + name)
    R.need(set(saved["rows"]) == set(saved["choices"]) == set(nodes), "FULL_NEW_TABLE", tag)
    values, selected = {}, {}
    stats = {"rows": 0, "prefixes": 0, "coordinate_relations": 0, "root_pairs": 0}
    for key in order:
        node, kept = nodes[key], saved["rows"][key]
        R.fields(kept, ("node", "n", "k", "b", "rank", "actions", "chosen_action", "chosen_action_scope", "value"), key)
        R.need(type(kept["actions"]) in (tuple, list) and len(kept["actions"]) == len(node["actions"]), "ALL_ACTIONS", key)
        checked = []
        for a, row in zip(node["actions"], kept["actions"]):
            kind, label, cost = a["kind"], a["label"], charge(graph, node, a)
            path = tag + "/" + a["id"]
            if kind == "stop":
                raw = R.pt(a["quality"] - P)
                expected = {"action": label, "kind": kind, "quality": a["quality"], "fee": P, "charge": cost}
            elif kind == "reset":
                child = values[a["child"]]
                raw = R.minus(child, R.pt(P))
                expected = {"action": label, "kind": kind, "child": a["child"],
                            "child_value": child, "fee": P, "discount": F(1), "charge": cost}
            else:
                atoms = a["atoms"]
                post = tuple((1 + x["bits"][0] * x["bits"][1]) * P for x in atoms)
                operands = tuple(R.minus(values[x["child"]], R.pt(post[i])) for i, x in enumerate(atoms))
                remaining_after = node["clock"]["remaining"] - H
                low = -1 - (node["b"] - 1) * P - CT * remaining_after
                R.need(all(low <= v[0] <= v[1] <= 0 for v in operands), "NEW_NET_COST_BOX", path)
                proof = V.verify_interval(row["risk"], a["p"], operands, H, beta, row_id=path)
                for name in stats: stats[name] += proof[name]
                raw = R.minus((proof["lower"], proof["upper"]), R.pt(P + CT * H))
                expected = {"action": label, "kind": kind, "children": tuple(x["child"] for x in atoms),
                            "child_values": tuple(values[x["child"]] for x in atoms),
                            "post_fees": post, "net_boxes": operands, "pre_fee": P + CT * H,
                            "discount": F(1), "charge": cost, "risk": row["risk"]}
            low = -1 - node["b"] * P - node["clock"]["remaining"] * CT
            value = R.meet(raw, (low, Z))
            expected.update({"raw_enclosure": raw, "value": value, "proved_domain_intersection_only": True})
            R.equal(row, expected, path)
            checked.append(expected)
        if choices is None:
            low, high = max(a["value"][0] for a in checked), max(a["value"][1] for a in checked)
            label = next(a["action"] for a in checked if a["value"][0] == low)
            value = (low, high)
        else:
            label = choices[key]
            value = next(a["value"] for a in checked if a["action"] == label)
        selected[key], values[key] = label, value
        expected = {"node": key, "n": node["n"], "k": node["k"], "b": node["b"], "rank": node["rank"],
                    "actions": tuple(checked), "chosen_action": label,
                    "chosen_action_scope": "DISPLAY_MAX_LOWER_ONLY" if choices is None else "FIXED_POLICY", "value": value}
        R.equal(kept, expected, tag + "." + key)
    root = R.total(R.scale(r["mu"], R.minus(values[r["root"]], R.pt(r["setup_fee"]))) for r in graph["requests"])
    R.equal(saved["choices"], selected, tag + ".full_policy")
    R.equal(saved["root"], root, tag + ".fixed_mu_root")
    return {"root": root, "values": values, "choices": selected, "kernel_checks": stats}


def decomposition(graph, own, saved):
    R.fields(saved, ("schema", "operator_id", "nominal_law_p_not_risk_q", "discounted_quantities_used", "nodes", "root"), "decomp")
    for name, value in {"schema": "ndu.q4.duration-compute-decomposition.v1", "operator_id": K.OPERATOR,
                        "nominal_law_p_not_risk_q": True, "discounted_quantities_used": False}.items():
        R.equal(saved[name], value, "decomp." + name)
    R.need(set(saved["nodes"]) == set(graph["nodes"]), "ALL_DECOMP_NODES", "decomp.nodes")
    computed = {}
    for key in own["node_order"]:
        node = graph["nodes"][key]
        a = next(a for a in node["actions"] if a["label"] == own["choices"][key])
        row = next(r for r in own["rows"][key]["actions"] if r["action"] == a["label"])
        if a["kind"] == "stop":
            q, c, t, risk = a["quality"], P, Z, R.pt(Z)
            dq, dc, dt = list(a["dquality"]), [Z] * 3, [Z] * 3
        elif a["kind"] == "reset":
            child = computed[a["child"]]
            q, c, t, risk = child["quality"], child["compute_fee"] + P, child["duration"], child["risk_cost"]
            dq, dc, dt = list(child["quality_jvp"]), list(child["compute_fee_jvp"]), list(child["duration_jvp"])
        else:
            q, c, t = Z, P, H
            dq, dc, dt = [Z] * 3, [Z] * 3, [Z] * 3
            mean, future_risk = R.pt(Z), R.pt(Z)
            for index, atom in enumerate(a["atoms"]):
                p, child = atom["p"], computed[atom["child"]]
                post = P * (1 + atom["bits"][0] * atom["bits"][1])
                q += p * child["quality"]
                c += p * (post + child["compute_fee"])
                t += p * child["duration"]
                for j in range(3):
                    dp = atom["dp"][j]
                    dq[j] += dp * child["quality"] + p * child["quality_jvp"][j]
                    dc[j] += dp * (post + child["compute_fee"]) + p * child["compute_fee_jvp"][j]
                    dt[j] += dp * child["duration"] + p * child["duration_jvp"][j]
                mean = R.plus(mean, R.scale(p, row["net_boxes"][index]))
                future_risk = R.plus(future_risk, R.scale(p, child["risk_cost"]))
            risk_value = (R.E.rational(row["risk"]["value"]["lower"], key), R.E.rational(row["risk"]["value"]["upper"], key))
            raw_premium = R.minus(mean, risk_value)
            premium = R.box((max(Z, raw_premium[0]), raw_premium[1]))
            risk = R.plus(premium, future_risk)
        time_fee = t * CT
        identity = R.minus(R.pt(q - c - time_fee), risk)
        R.need(0 <= c <= node["b"] * P and 0 <= t <= node["clock"]["remaining"], "ACTUAL_COST_CAPACITY", key)
        expected = {"quality": q, "compute_fee": c, "duration": t, "time_fee": time_fee,
                    "total_cash_fee": c + time_fee, "risk_cost": risk, "quality_jvp": tuple(dq),
                    "compute_fee_jvp": tuple(dc), "duration_jvp": tuple(dt),
                    "time_fee_jvp": tuple(CT * x for x in dt), "identity_enclosure": identity,
                    "own_intersection": R.meet(identity, own["rows"][key]["value"])}
        R.equal(saved["nodes"][key], expected, key + ".full_nominal_decomposition")
        computed[key] = expected
    root = {}
    for name in ("quality", "compute_fee", "duration", "time_fee", "total_cash_fee"):
        root[name] = sum((r["mu"] * computed[r["root"]][name] for r in graph["requests"]), Z)
    for name in ("quality_jvp", "compute_fee_jvp", "duration_jvp", "time_fee_jvp"):
        root[name] = tuple(sum((r["mu"] * computed[r["root"]][name][j] for r in graph["requests"]), Z) for j in range(3))
    root["risk_cost"] = R.total(R.scale(r["mu"], computed[r["root"]]["risk_cost"]) for r in graph["requests"])
    root["identity_enclosure"] = R.minus(R.pt(root["quality"] - root["total_cash_fee"]), root["risk_cost"])
    root["own_intersection"] = R.meet(root["identity_enclosure"], own["root"])
    R.equal(saved["root"], root, "decomp.fixed_mu_root")
    return root
