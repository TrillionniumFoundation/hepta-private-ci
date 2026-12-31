"""Complete finite control values on the admitted synthetic physical graph.

Every action in an own table uses that same table's children. The optimal
table is an enclosure, not a differentiable policy. Its max-lower hint is
evaluated again as a complete feasible policy before reporting a lower.
"""
from fractions import Fraction
import gplus_kernel as G
import q4_boxes as B

F = Fraction
H = F(1, 4)
GAMMA = F(4, 5)
PRICE = F(1, 2000)
ZERO3 = (F(0), F(0), F(0))
INPUT_SHA = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"
OPERATOR = "ndu.output-control.finite-h-fuel.Gplus-gamma.fixed-mu.v1"
EXPECTED = {"requests": 2, "nodes": 564, "actions": 814,
            "stop_actions": 564, "reset_actions": 146, "flow_actions": 104,
            "atoms": 416, "nonstop_edges": 562, "own_reachable_nodes": 28,
            "own_stop_actions": 20, "own_reset_actions": 2,
            "own_flow_actions": 6, "own_atoms": 24}


def validate_graph(graph):
    B.need(type(graph) is dict and graph["schema"] == "ndu.four-coordinate.physical-history-graph.v1"
           and graph["operator_id"] == OPERATOR and graph["fixed_inputs_sha256"] == INPUT_SHA,
           "Exact physical graph/input/operator identity")
    B.need(graph["jvp_convention"] == "total shared-theta derivatives at fixed history; direction-major"
           and graph["root_aggregation"] == "fixed_external_expectation"
           and graph["risk_values_computed"] is False and graph["reverse_computed"] is False,
           "Physical producer supplies primitives only; total derivative convention")
    B.need(graph["counts"] == EXPECTED and graph["h"] == H and graph["rho"] == 1
           and graph["gamma"] == GAMMA and graph["price"] == PRICE
           and graph["beta_primary"] == F(1, 2) and graph["beta_control"] == F(0),
           "Fixed model, complete structural counters")
    theta = graph["parameters"]["shared_theta"]
    B.need(type(theta) is tuple and len(theta) == 3
           and all(type(t) is F and -1 <= t <= 1 for t in theta), "Shared theta box")
    nodes, order = graph["nodes"], graph["node_order"]
    B.need(type(nodes) is dict and type(order) is tuple and len(order) == 564
           and len(set(order)) == 564 and set(order) == set(nodes), "Complete immutable history IDs")
    requests = graph["requests"]
    B.need(type(requests) is tuple and len(requests) == 2, "Two fixed requests")
    for i, r in enumerate(requests):
        B.need(r["id"] == "x" + str(i) and r["index"] == i
               and type(r["mu"]) is F and r["mu"] == F(1, 2) and r["dmu"] == ZERO3
               and r["setup_fee"] == F(0) and r["dsetup_fee"] == ZERO3
               and r["root"] == r["id"] + "/root", "Fixed external mu, no task reweighting")
    count = {"stop": 0, "reset": 0, "flow": 0, "atoms": 0}
    for node_id in order:
        n = nodes[node_id]
        B.need(n["id"] == node_id and all(type(n[k]) is int for k in ("n", "k", "b", "rank"))
               and 0 <= n["n"] <= 2 and 0 <= n["k"] <= 1 and 1 <= n["b"] <= 8
               and n["rank"] == 2 * n["n"] + n["k"], "Fuel/time/cash rank")
        B.need(n["clock"]["elapsed"] == (2 - n["n"]) * H
               and n["clock"]["remaining"] == n["n"] * H, "Physical clock")
        for field in ("z", "raw", "origin"):
            B.need(type(n[field]) is tuple and len(n[field]) == 4
                   and all(type(x) is F and 0 <= x <= 1 for x in n[field]), "Physical [0,1]^4")
        actions = n["actions"]
        labels = ("stop",) + (("reset",) if n["k"] else ()) + (("A", "B") if n["n"] else ())
        B.need(type(actions) is tuple and tuple(a["label"] for a in actions) == labels
               and n["legal_labels"] == labels, "All legal actions, including terminal Reset")
        for a in actions:
            kind = a["kind"]
            B.need(kind in ("stop", "reset", "flow") and a["id"] == node_id + "::" + a["label"],
                   "Actual action identity")
            count[kind] += 1
            if kind == "stop":
                B.need(a["quality"] == -1 + sum(n["raw"], F(0)) / 4
                       and a["dquality"] == tuple(sum(d, F(0)) / 4 for d in n["draw"])
                       and a["stop_fee"] == PRICE and a["dstop_fee"] == ZERO3
                       and a["resource_units"] == 1 and a["budget_after"] == n["b"] - 1,
                       "Stop quality, total JVP and exactly one price")
                continue
            if kind == "reset":
                child = nodes[a["child"]]
                B.need(a["reset_fee"] == PRICE and a["dreset_fee"] == ZERO3
                       and a["discount"] == F(1) and child["n"] == n["n"]
                       and child["k"] == n["k"] - 1 and child["b"] == n["b"] - 1
                       and child["z"] == n["origin"] and child["dz"] == n["dorigin"]
                       and child["raw"] == n["raw"] and child["draw"] == n["draw"]
                       and child["rank"] < n["rank"], "Unit-discount same-theta Reset, raw carry")
                continue
            B.need(a["pre_fee"] == PRICE and a["dpre_fee"] == ZERO3
                   and a["discount"] == GAMMA and a["time_increment"] == H
                   and a["dtime_increment"] == ZERO3 and len(a["atoms"]) == 4,
                   "Fixed Flow price/time/discount and complete atoms")
            p = a["p"]
            B.need(type(p) is tuple and len(p) == 4 and all(type(x) is F and x >= F(23, 128) for x in p)
                   and sum(p, F(0)) == 1, "Actual positive nominal law, never risk q")
            B.need(len(a["p_jvp"]) == 3 and all(len(d) == 4 and sum(d, F(0)) == 0 for d in a["p_jvp"]),
                   "Three exact simplex-tangent directions")
            for j, atom in enumerate(a["atoms"]):
                child = nodes[atom["child"]]
                units = 2 if j == 3 else 1
                B.need(atom["index"] == j and atom["p"] == p[j]
                       and atom["dp"] == tuple(a["p_jvp"][d][j] for d in range(3))
                       and atom["post_fee"] == units * PRICE and atom["dpost_fee"] == ZERO3
                       and child["n"] == n["n"] - 1 and child["k"] == n["k"]
                       and child["b"] == n["b"] - 1 - units and child["rank"] < n["rank"],
                       "Actual child, atom price and total law direction")
                count["atoms"] += 1
    B.need(count == {"stop": 564, "reset": 146, "flow": 104, "atoms": 416}, "Complete action census")
    choices = graph["fixed_own_policy"]["choices"]
    B.need(set(choices) == set(nodes) and all(choices[k] in nodes[k]["legal_labels"] for k in nodes),
           "Full fixed history policy")
    return tuple(sorted(order, key=lambda k: (nodes[k]["rank"], order.index(k))))


def action_values(node, values, h, beta, budget, tag):
    records = []
    for action in node["actions"]:
        kind = action["kind"]
        if kind == "stop":
            value = B.point(action["quality"] - action["stop_fee"])
            record = {"action": action["label"], "kind": kind, "value": value,
                      "quality": action["quality"], "fee": action["stop_fee"]}
        elif kind == "reset":
            child = values[action["child"]]
            value = B.sub(child, B.point(action["reset_fee"]))
            record = {"action": action["label"], "kind": kind, "value": value,
                      "child": action["child"], "child_value": child,
                      "fee": action["reset_fee"], "discount": F(1)}
        else:
            atoms = action["atoms"]
            operands = tuple(B.sub(values[a["child"]], B.point(a["post_fee"])) for a in atoms)
            domain = (-1 - (node["b"] - 1) * PRICE, F(0))
            B.need(all(domain[0] <= v[0] <= v[1] <= domain[1] for v in operands),
                   "Net-child cash domain includes post fees")
            risk = G.enclose(action["p"], operands, h, beta, budget,
                             row_id=tag + "/" + action["id"])
            risk_value = B.from_kernel_interval(risk["value"])
            value = B.sub(B.scale(action["discount"], risk_value), B.point(action["pre_fee"]))
            record = {"action": action["label"], "kind": kind, "value": value,
                      "children": tuple(a["child"] for a in atoms),
                      "child_values": tuple(values[a["child"]] for a in atoms),
                      "post_fees": tuple(a["post_fee"] for a in atoms),
                      "net_boxes": operands, "pre_fee": action["pre_fee"],
                      "discount": action["discount"], "risk": risk}
        raw = value
        value = B.intersect(value, (-1 - node["b"] * PRICE, F(0)))
        record["raw_enclosure"] = raw
        record["value"] = value
        record["cash_domain_intersection_only"] = True
        records.append(record)
    return tuple(records)


def evaluate(graph, beta, budget, tag, choices=None, guard=lambda: None):
    B.need(type(beta) is F and beta in (F(0), F(1, 2)), "Registered operator only")
    B.need(type(budget) is G.KernelBudget and type(tag) is str and len(tag) <= 32,
           "New explicit arithmetic owner and row prefix")
    order = validate_graph(graph)
    nodes = graph["nodes"]
    if choices is not None:
        B.need(type(choices) is dict and set(choices) == set(nodes)
               and all(choices[k] in nodes[k]["legal_labels"] for k in nodes), "Complete feasible policy")
    values, rows, hints = {}, {}, {}
    for node_id in order:
        guard()
        node = nodes[node_id]
        actions = action_values(node, values, graph["h"], beta, budget, tag)
        if choices is None:
            low = max(a["value"][0] for a in actions)
            high = max(a["value"][1] for a in actions)
            hint = next(a["action"] for a in actions if a["value"][0] == low)
            value = B.box((low, high))
        else:
            hint = choices[node_id]
            value = next(a["value"] for a in actions if a["action"] == hint)
        values[node_id] = value
        hints[node_id] = hint
        rows[node_id] = {"node": node_id, "n": node["n"], "k": node["k"], "b": node["b"],
                         "rank": node["rank"], "actions": actions, "chosen_action": hint,
                         "chosen_action_scope": "DISPLAY_MAX_LOWER_ONLY" if choices is None else "FIXED_POLICY",
                         "value": value}
    root = B.total(B.scale(r["mu"], B.sub(values[r["root"]], B.point(r["setup_fee"])))
                   for r in graph["requests"])
    return {"schema": "ndu.q4.complete-values.v1", "tag": tag, "beta": beta,
            "kind": "OPTIMAL_ENCLOSURE" if choices is None else "OWN_POLICY",
            "node_order": order, "rows": rows, "choices": hints,
            "root": root, "fixed_external_mu": tuple(r["mu"] for r in graph["requests"]),
            "complete_nodes": 564, "complete_action_slots": 814,
            "own_children_only": choices is not None}


def nominal_decomposition(graph, table, guard=lambda: None):
    B.need(table["kind"] == "OWN_POLICY", "Decomposition of one actual policy only")
    result = {}
    for node_id in table["node_order"]:
        guard()
        n = graph["nodes"][node_id]
        a = next(a for a in n["actions"] if a["label"] == table["choices"][node_id])
        r = next(r for r in table["rows"][node_id]["actions"] if r["action"] == a["label"])
        if a["kind"] == "stop":
            quality, fee = a["quality"], a["stop_fee"]
            uq, cash, risk_cost = quality, fee, B.point(F(0))
        elif a["kind"] == "reset":
            c = result[a["child"]]
            quality, fee = c["discounted_quality"], c["discounted_fee"] + a["reset_fee"]
            uq, cash, risk_cost = c["undiscounted_quality"], c["cash_fee"] + a["reset_fee"], c["risk_cost"]
        else:
            atoms, p, gamma = a["atoms"], a["p"], a["discount"]
            quality = gamma * sum((p[i] * result[x["child"]]["discounted_quality"] for i, x in enumerate(atoms)), F(0))
            fee = a["pre_fee"] + gamma * sum((p[i] * (x["post_fee"] + result[x["child"]]["discounted_fee"]) for i, x in enumerate(atoms)), F(0))
            uq = sum((p[i] * result[x["child"]]["undiscounted_quality"] for i, x in enumerate(atoms)), F(0))
            cash = a["pre_fee"] + sum((p[i] * (x["post_fee"] + result[x["child"]]["cash_fee"]) for i, x in enumerate(atoms)), F(0))
            mean = B.total(B.scale(p[i], x) for i, x in enumerate(r["net_boxes"]))
            premium_raw = B.sub(mean, B.from_kernel_interval(r["risk"]["value"]))
            premium = B.box((max(F(0), premium_raw[0]), premium_raw[1]))
            risk_cost = B.scale(gamma, B.add(premium, B.total(
                B.scale(p[i], result[x["child"]]["risk_cost"]) for i, x in enumerate(atoms))))
        decomposition = B.sub(B.point(quality - fee), risk_cost)
        same_value = B.intersect(decomposition, table["rows"][node_id]["value"])
        B.need(0 <= cash <= n["b"] * PRICE, "Undiscounted cash ledger is distinct from utility")
        result[node_id] = {"discounted_quality": quality, "discounted_fee": fee,
                           "undiscounted_quality": uq, "cash_fee": cash, "risk_cost": risk_cost,
                           "identity_enclosure": decomposition, "own_value_intersection": same_value}
    roots = {}
    for name in ("discounted_quality", "discounted_fee", "undiscounted_quality", "cash_fee"):
        roots[name] = sum((r["mu"] * (result[r["root"]][name] +
                          (r["setup_fee"] if name in ("discounted_fee", "cash_fee") else F(0)))
                          for r in graph["requests"]), F(0))
    roots["risk_cost"] = B.total(B.scale(r["mu"], result[r["root"]]["risk_cost"]) for r in graph["requests"])
    roots["value_identity"] = B.sub(B.point(roots["discounted_quality"] - roots["discounted_fee"]), roots["risk_cost"])
    roots["intersection"] = B.intersect(roots["value_identity"], table["root"])
    return {"schema": "ndu.q4.quality-cost-risk-decomposition.v1", "nodes": result, "root": roots,
            "no_op_discount_caution": "Discounted negative quality may improve by waiting without physical quality gain"}
