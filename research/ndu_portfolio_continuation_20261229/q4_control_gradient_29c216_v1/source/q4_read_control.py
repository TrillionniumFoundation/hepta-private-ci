"""Independent saved control equations. No producer or physical-model import."""
from fractions import Fraction
import verify_gplus as V
import q4_read_exact as R

F = Fraction
Z, P = F(0), F(1, 2000)


def table(graph, saved, beta, tag, choices=None):
    R.fields(saved, ("schema", "tag", "beta", "kind", "node_order", "rows", "choices", "root",
             "fixed_external_mu", "complete_nodes", "complete_action_slots", "own_children_only"), tag)
    nodes = graph["nodes"]
    order = tuple(sorted(graph["node_order"], key=lambda k: (nodes[k]["rank"], graph["node_order"].index(k))))
    for key, value in {"schema": "ndu.q4.complete-values.v1", "tag": tag, "beta": beta,
            "kind": "OPTIMAL_ENCLOSURE" if choices is None else "OWN_POLICY", "node_order": order,
            "fixed_external_mu": (F(1, 2), F(1, 2)), "complete_nodes": 564,
            "complete_action_slots": 814, "own_children_only": choices is not None}.items():
        R.equal(saved[key], value, tag + "." + key)
    R.need(set(saved["rows"]) == set(nodes) and set(saved["choices"]) == set(nodes), "FULL_TABLE", tag)
    values, selected = {}, {}
    statistics = {"rows": 0, "prefixes": 0, "coordinate_relations": 0, "root_pairs": 0}
    for node_id in order:
        node = nodes[node_id]
        kept = saved["rows"][node_id]
        R.fields(kept, ("node", "n", "k", "b", "rank", "actions", "chosen_action", "chosen_action_scope", "value"), node_id)
        R.need(type(kept["actions"]) in (list, tuple) and len(kept["actions"]) == len(node["actions"]), "ALL_ACTIONS", node_id)
        checked = []
        for action, row in zip(node["actions"], kept["actions"]):
            kind, label = action["kind"], action["label"]
            path = tag + "/" + action["id"]
            if kind == "stop":
                raw = R.pt(action["quality"] - action["stop_fee"])
                expected = {"action": label, "kind": kind, "quality": action["quality"], "fee": action["stop_fee"]}
            elif kind == "reset":
                child = values[action["child"]]
                raw = R.minus(child, R.pt(action["reset_fee"]))
                expected = {"action": label, "kind": kind, "child": action["child"], "child_value": child,
                            "fee": action["reset_fee"], "discount": F(1)}
            else:
                atoms = action["atoms"]
                operands = tuple(R.minus(values[a["child"]], R.pt(a["post_fee"])) for a in atoms)
                low = -1 - (node["b"] - 1) * P
                R.need(all(low <= v[0] <= v[1] <= 0 for v in operands), "NET_CASH_BOX", path)
                proof = V.verify_interval(row["risk"], action["p"], operands, graph["h"], beta, row_id=path)
                for key in statistics: statistics[key] += proof[key]
                raw = R.minus(R.scale(action["discount"], (proof["lower"], proof["upper"])), R.pt(action["pre_fee"]))
                expected = {"action": label, "kind": kind, "children": tuple(a["child"] for a in atoms),
                            "child_values": tuple(values[a["child"]] for a in atoms),
                            "post_fees": tuple(a["post_fee"] for a in atoms), "net_boxes": operands,
                            "pre_fee": action["pre_fee"], "discount": action["discount"], "risk": row["risk"]}
            value = R.meet(raw, (-1 - node["b"] * P, Z))
            expected.update({"value": value, "raw_enclosure": raw, "cash_domain_intersection_only": True})
            R.equal(row, expected, path)
            checked.append(expected)
        if choices is None:
            low = max(a["value"][0] for a in checked)
            high = max(a["value"][1] for a in checked)
            selected[node_id] = next(a["action"] for a in checked if a["value"][0] == low)
            value = (low, high)
        else:
            selected[node_id] = choices[node_id]
            value = next(a["value"] for a in checked if a["action"] == selected[node_id])
        values[node_id] = value
        expected_row = {"node": node_id, "n": node["n"], "k": node["k"], "b": node["b"],
            "rank": node["rank"], "actions": tuple(checked), "chosen_action": selected[node_id],
            "chosen_action_scope": "DISPLAY_MAX_LOWER_ONLY" if choices is None else "FIXED_POLICY", "value": value}
        R.equal(kept, expected_row, tag + "." + node_id)
    root = R.total(R.scale(r["mu"], R.minus(values[r["root"]], R.pt(r["setup_fee"]))) for r in graph["requests"])
    R.equal(saved["choices"], selected, tag + ".policy")
    R.equal(saved["root"], root, tag + ".fixed_mu_root")
    return {"root": root, "choices": selected, "values": values, "kernel_checks": statistics}


def decomposition(graph, own, saved):
    R.fields(saved, ("schema", "nodes", "root", "no_op_discount_caution"), "decomposition")
    R.equal(saved["schema"], "ndu.q4.quality-cost-risk-decomposition.v1", "decomposition.schema")
    R.equal(saved["no_op_discount_caution"], "Discounted negative quality may improve by waiting without physical quality gain", "decomposition.caution")
    R.need(set(saved["nodes"]) == set(graph["nodes"]), "FULL_DECOMPOSITION", "decomposition")
    computed = {}
    for key in own["node_order"]:
        node = graph["nodes"][key]
        a = next(a for a in node["actions"] if a["label"] == own["choices"][key])
        row = next(x for x in own["rows"][key]["actions"] if x["action"] == a["label"])
        if a["kind"] == "stop":
            quality, fee, uq, cash = a["quality"], a["stop_fee"], a["quality"], a["stop_fee"]
            risk = R.pt(Z)
        elif a["kind"] == "reset":
            x = computed[a["child"]]
            quality, fee, uq, cash = x["discounted_quality"], x["discounted_fee"] + a["reset_fee"], x["undiscounted_quality"], x["cash_fee"] + a["reset_fee"]
            risk = x["risk_cost"]
        else:
            quality = uq = Z
            fee = cash = a["pre_fee"]
            child_risk, mean = R.pt(Z), R.pt(Z)
            for i, atom in enumerate(a["atoms"]):
                p, c = atom["p"], computed[atom["child"]]
                quality += a["discount"] * p * c["discounted_quality"]
                fee += a["discount"] * p * (atom["post_fee"] + c["discounted_fee"])
                uq += p * c["undiscounted_quality"]
                cash += p * (atom["post_fee"] + c["cash_fee"])
                mean = R.plus(mean, R.scale(p, row["net_boxes"][i]))
                child_risk = R.plus(child_risk, R.scale(p, c["risk_cost"]))
            risk_value = (R.E.rational(row["risk"]["value"]["lower"], key), R.E.rational(row["risk"]["value"]["upper"], key))
            premium_raw = R.minus(mean, risk_value)
            premium = R.box((max(Z, premium_raw[0]), premium_raw[1]))
            risk = R.scale(a["discount"], R.plus(premium, child_risk))
        identity = R.minus(R.pt(quality - fee), risk)
        expected = {"discounted_quality": quality, "discounted_fee": fee, "undiscounted_quality": uq,
                    "cash_fee": cash, "risk_cost": risk, "identity_enclosure": identity,
                    "own_value_intersection": R.meet(identity, own["rows"][key]["value"])}
        R.need(0 <= cash <= node["b"] * P, "CASH_NOT_DISCOUNTED", key)
        R.equal(saved["nodes"][key], expected, key + ".decomposition")
        computed[key] = expected
    roots = {}
    for name in ("discounted_quality", "discounted_fee", "undiscounted_quality", "cash_fee"):
        entries = [r["mu"] * (computed[r["root"]][name] +
                   (r["setup_fee"] if name in ("discounted_fee", "cash_fee") else Z))
                   for r in graph["requests"]]
        roots[name] = sum(entries, Z)
    roots["risk_cost"] = R.total(R.scale(r["mu"], computed[r["root"]]["risk_cost"]) for r in graph["requests"])
    roots["value_identity"] = R.minus(R.pt(roots["discounted_quality"] - roots["discounted_fee"]), roots["risk_cost"])
    roots["intersection"] = R.meet(roots["value_identity"], own["root"])
    R.equal(saved["root"], roots, "decomposition.root")
    return roots
