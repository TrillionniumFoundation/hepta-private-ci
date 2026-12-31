"""New gamma-one value and explicit duration/compute accounting.

The physical parent is validated under its original identity. Its old gamma
metadata is not a utility coefficient in any function below.
"""
from fractions import Fraction
import gplus_kernel as G
import q4_boxes as B
import q4_control as PhysicalContract
import dc_contract as K

F = Fraction
PRICE, H, TIME_PRICE, GAMMA = K.P, K.H, K.TIME_PRICE, K.GAMMA
Z, ZERO3 = K.ZERO, K.ZERO3


def validate_graph(graph):
    return PhysicalContract.validate_graph(graph)


def domain(node):
    return (-1 - node["b"] * PRICE - node["n"] * H * TIME_PRICE, Z)


def charge(graph, node, action):
    """Derive charge from actual budget and clock differences, not value data."""
    kind = action["kind"]
    if kind == "stop":
        units = node["b"] - action["budget_after"]
        dt = action["clock_after"]["elapsed"] - node["clock"]["elapsed"]
        B.need(units == action["resource_units"] == 1 and dt == 0, "Stop resource/clock")
        return {"kind": kind, "compute_units": units, "compute_fee": PRICE * units,
                "duration": dt, "time_fee": TIME_PRICE * dt}
    if kind == "reset":
        child = graph["nodes"][action["child"]]
        units = node["b"] - child["b"]
        dt = child["clock"]["elapsed"] - node["clock"]["elapsed"]
        B.need(units == action["resource_units"] == 1 and dt == 0
               and child["n"] == node["n"] and child["k"] == node["k"] - 1,
               "Reset actual resource/zero-duration/fuel")
        return {"kind": kind, "compute_units": units, "compute_fee": PRICE * units,
                "duration": dt, "time_fee": TIME_PRICE * dt}
    pre = node["b"] - action["budget_after_pre"]
    B.need(pre == action["pre_resource_units"] == 1, "Actual pre-compute unit")
    rows = []
    for atom in action["atoms"]:
        child = graph["nodes"][atom["child"]]
        post = action["budget_after_pre"] - child["b"]
        dt = child["clock"]["elapsed"] - node["clock"]["elapsed"]
        B.need(post == atom["post_resource_units"] == (2 if atom["index"] == 3 else 1)
               and dt == action["time_increment"] == H
               and child["n"] == node["n"] - 1 and child["k"] == node["k"],
               "Actual post unit and duration for every physical atom")
        rows.append({"atom_index": atom["index"], "child": atom["child"],
                     "budget_before": node["b"], "budget_after_pre": action["budget_after_pre"],
                     "budget_after": child["b"], "post_units": post,
                     "post_fee": post * PRICE, "duration": dt})
    duration = rows[0]["duration"]
    B.need(all(r["duration"] == duration for r in rows), "Only deterministic duration is charged outside G+")
    return {"kind": kind, "pre_units": pre, "compute_pre_fee": pre * PRICE,
            "duration": duration, "time_fee": duration * TIME_PRICE,
            "effective_pre_fee": pre * PRICE + duration * TIME_PRICE,
            "post": tuple(rows), "discount": GAMMA,
            "physical_parent_gamma_metadata_not_used": graph["gamma"]}


def ledger(graph):
    validate_graph(graph)
    out = {}
    for key in graph["node_order"]:
        node = graph["nodes"][key]
        spent = 8 - node["b"]
        elapsed = node["clock"]["elapsed"]
        B.need(node["spent_resource_units"] == spent and
               node["paid_undiscounted_fees"] == spent * PRICE
               and elapsed == (2 - node["n"]) * H, "Actual past resource and elapsed ledger")
        out[key] = {"node": key, "compute_units_paid": spent,
                    "compute_fee_paid": spent * PRICE, "elapsed": elapsed,
                    "time_fee_paid": elapsed * TIME_PRICE,
                    "total_fee_paid": spent * PRICE + elapsed * TIME_PRICE,
                    "remaining_cost_capacity": node["b"] * PRICE + node["n"] * H * TIME_PRICE,
                    "value_domain": domain(node),
                    "actions": {a["label"]: charge(graph, node, a) for a in node["actions"]}}
    return {"schema": "ndu.q4.duration-compute-ledger.v1", "operator_id": K.OPERATOR,
            "compute_unit_price": PRICE, "time_unit_price": TIME_PRICE,
            "past_fees_subtracted_from_continuation_again": False,
            "reference_counters_not_hardware_calibration": True, "nodes": out}


def action_values(graph, node, values, beta, budget, tag):
    records = []
    for action in node["actions"]:
        kind, cost = action["kind"], charge(graph, node, action)
        if kind == "stop":
            raw = B.point(action["quality"] - cost["compute_fee"] - cost["time_fee"])
            r = {"action": action["label"], "kind": kind, "quality": action["quality"],
                 "fee": cost["compute_fee"], "charge": cost}
        elif kind == "reset":
            child = values[action["child"]]
            raw = B.sub(child, B.point(cost["compute_fee"] + cost["time_fee"]))
            r = {"action": action["label"], "kind": kind, "child": action["child"],
                 "child_value": child, "fee": cost["compute_fee"], "discount": F(1), "charge": cost}
        else:
            atoms = action["atoms"]
            post = tuple(x["post_fee"] for x in cost["post"])
            operands = tuple(B.sub(values[a["child"]], B.point(post[i])) for i, a in enumerate(atoms))
            low = -1 - (node["b"] - 1) * PRICE - (node["n"] - 1) * H * TIME_PRICE
            B.need(all(low <= v[0] <= v[1] <= 0 for v in operands), "New net-child cost domain")
            risk = G.enclose(action["p"], operands, H, beta, budget, row_id=tag + "/" + action["id"])
            raw = B.sub(B.from_kernel_interval(risk["value"]), B.point(cost["effective_pre_fee"]))
            r = {"action": action["label"], "kind": kind,
                 "children": tuple(a["child"] for a in atoms),
                 "child_values": tuple(values[a["child"]] for a in atoms),
                 "post_fees": post, "net_boxes": operands,
                 "pre_fee": cost["effective_pre_fee"], "discount": GAMMA,
                 "charge": cost, "risk": risk}
        value = B.intersect(raw, domain(node))
        r.update({"raw_enclosure": raw, "value": value, "proved_domain_intersection_only": True})
        records.append(r)
    return tuple(records)


def evaluate(graph, beta, budget, tag, choices=None, guard=lambda: None):
    B.need(type(beta) is F and beta in (F(0), F(1, 2)) and
           type(budget) is G.KernelBudget and type(tag) is str and len(tag) <= 32,
           "Fixed new profile and explicit arithmetic budget")
    order = validate_graph(graph)
    nodes = graph["nodes"]
    if choices is not None:
        B.need(type(choices) is dict and set(choices) == set(nodes) and
               all(choices[n] in nodes[n]["legal_labels"] for n in nodes), "Full feasible own policy")
    values, rows, hints = {}, {}, {}
    for key in order:
        guard()
        node = nodes[key]
        actions = action_values(graph, node, values, beta, budget, tag)
        if choices is None:
            value = B.box((max(a["value"][0] for a in actions), max(a["value"][1] for a in actions)))
            selected = next(a["action"] for a in actions if a["value"][0] == value[0])
        else:
            selected = choices[key]
            value = next(a["value"] for a in actions if a["action"] == selected)
        values[key], hints[key] = value, selected
        rows[key] = {"node": key, "n": node["n"], "k": node["k"], "b": node["b"],
                     "rank": node["rank"], "actions": actions, "chosen_action": selected,
                     "chosen_action_scope": "DISPLAY_MAX_LOWER_ONLY" if choices is None else "FIXED_POLICY",
                     "value": value}
    root = B.total(B.scale(r["mu"], B.sub(values[r["root"]], B.point(r["setup_fee"])))
                   for r in graph["requests"])
    return {"schema": "ndu.q4.duration-compute-values.v1", "operator_id": K.OPERATOR,
            "gamma": GAMMA, "compute_unit_price": PRICE, "time_unit_price": TIME_PRICE,
            "tag": tag, "beta": beta, "kind": "OPTIMAL_ENCLOSURE" if choices is None else "OWN_POLICY",
            "node_order": order, "rows": rows, "choices": hints, "root": root,
            "fixed_external_mu": (F(1, 2), F(1, 2)), "complete_nodes": 564,
            "complete_action_slots": 814, "own_children_only": choices is not None}


def decomposition(graph, own, guard=lambda: None):
    B.need(own["kind"] == "OWN_POLICY" and own["operator_id"] == K.OPERATOR, "One new own policy")
    computed = {}
    for key in own["node_order"]:
        guard()
        node = graph["nodes"][key]
        a = next(a for a in node["actions"] if a["label"] == own["choices"][key])
        row = next(r for r in own["rows"][key]["actions"] if r["action"] == a["label"])
        cost = charge(graph, node, a)
        if a["kind"] == "stop":
            quality, comp, duration = a["quality"], cost["compute_fee"], cost["duration"]
            dq, dc, dd = a["dquality"], ZERO3, ZERO3
            risk = B.point(Z)
        elif a["kind"] == "reset":
            c = computed[a["child"]]
            quality, comp, duration = c["quality"], c["compute_fee"] + cost["compute_fee"], c["duration"]
            dq, dc, dd = c["quality_jvp"], c["compute_fee_jvp"], c["duration_jvp"]
            risk = c["risk_cost"]
        else:
            atoms = a["atoms"]
            children = tuple(computed[x["child"]] for x in atoms)
            quality = sum((x["p"] * children[i]["quality"] for i, x in enumerate(atoms)), Z)
            comp = cost["compute_pre_fee"] + sum((x["p"] * (cost["post"][i]["post_fee"] + children[i]["compute_fee"])
                                                  for i, x in enumerate(atoms)), Z)
            duration = cost["duration"] + sum((x["p"] * children[i]["duration"] for i, x in enumerate(atoms)), Z)
            dq = tuple(sum((x["dp"][j] * children[i]["quality"] + x["p"] * children[i]["quality_jvp"][j]
                            for i, x in enumerate(atoms)), Z) for j in range(3))
            dc = tuple(sum((x["dp"][j] * (cost["post"][i]["post_fee"] + children[i]["compute_fee"])
                            + x["p"] * children[i]["compute_fee_jvp"][j] for i, x in enumerate(atoms)), Z)
                       for j in range(3))
            dd = tuple(sum((x["dp"][j] * children[i]["duration"] + x["p"] * children[i]["duration_jvp"][j]
                            for i, x in enumerate(atoms)), Z) for j in range(3))
            mean = B.total(B.scale(x["p"], row["net_boxes"][i]) for i, x in enumerate(atoms))
            premium_raw = B.sub(mean, B.from_kernel_interval(row["risk"]["value"]))
            premium = B.box((max(Z, premium_raw[0]), premium_raw[1]))
            risk = B.add(premium, B.total(B.scale(x["p"], children[i]["risk_cost"]) for i, x in enumerate(atoms)))
        time_fee = TIME_PRICE * duration
        value = B.sub(B.point(quality - comp - time_fee), risk)
        B.need(0 <= comp <= node["b"] * PRICE and 0 <= duration <= node["n"] * H,
               "Nominal expected actual resource and duration bounds")
        computed[key] = {"quality": quality, "compute_fee": comp, "duration": duration,
                         "time_fee": time_fee, "total_cash_fee": comp + time_fee,
                         "risk_cost": risk, "quality_jvp": dq, "compute_fee_jvp": dc,
                         "duration_jvp": dd, "time_fee_jvp": tuple(TIME_PRICE * x for x in dd),
                         "identity_enclosure": value, "own_intersection": B.intersect(value, own["rows"][key]["value"])}
    root = {}
    for name in ("quality", "compute_fee", "duration", "time_fee", "total_cash_fee"):
        root[name] = sum((r["mu"] * computed[r["root"]][name] for r in graph["requests"]), Z)
    for name in ("quality_jvp", "compute_fee_jvp", "duration_jvp", "time_fee_jvp"):
        root[name] = tuple(sum((r["mu"] * computed[r["root"]][name][j] for r in graph["requests"]), Z)
                           for j in range(3))
    root["risk_cost"] = B.total(B.scale(r["mu"], computed[r["root"]]["risk_cost"]) for r in graph["requests"])
    root["identity_enclosure"] = B.sub(B.point(root["quality"] - root["total_cash_fee"]), root["risk_cost"])
    root["own_intersection"] = B.intersect(root["identity_enclosure"], own["root"])
    return {"schema": "ndu.q4.duration-compute-decomposition.v1", "operator_id": K.OPERATOR,
            "nominal_law_p_not_risk_q": True, "discounted_quantities_used": False,
            "nodes": computed, "root": root}
