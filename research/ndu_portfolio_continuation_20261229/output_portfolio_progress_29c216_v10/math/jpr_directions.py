"""Saved JVP/adjoint equations; square witnesses only, no producer imports."""
from fractions import Fraction
import q4_read_exact as R
import dc_contract as K
import jp_contract as J

F = Fraction
Z, O = F(0), F(1)


def selected(graph, own, key):
    label = own["choices"][key]
    action = next(a for a in graph["nodes"][key]["actions"] if a["label"] == label)
    row = next(a for a in own["rows"][key]["actions"] if a["action"] == label)
    return action, row


def net(own, action):
    return tuple(R.minus(own["rows"][a["child"]]["value"], R.pt(a["post_fee"])) for a in action["atoms"])


def positive(values, beta, path):
    span = max(v[1] for v in values) - min(v[0] for v in values)
    R.need(span <= F(803, 800) and 1 - beta * span >= F(797, 1600), "FULL_POSITIVE_SUPPORT", path)
    return span


def verify_moment(graph, own, saved):
    R.fields(saved, ("schema", "operator_id", "policy_identity", "gamma", "time_unit_price", "beta", "node_order", "nodes", "gradient", "directions",
             "fixed_h_beta_mu", "max_differentiated", "primitive_derivative_scope"), "moment")
    R.equal(own["kind"], "OWN_POLICY", "moment.own")
    R.equal(own["operator_id"], K.OPERATOR, "moment.new_operator")
    R.equal(own["gamma"], F(1), "moment.no_discount")
    R.need(type(own["choices"]) is dict and set(own["choices"]) == set(graph["nodes"]) and
           all(own["choices"][k] in graph["nodes"][k]["legal_labels"] for k in graph["nodes"]),
           "FULL_FROZEN_FEASIBLE_POLICY", "moment.policy")
    for k, v in {"schema": "ndu.q4.joint-frozen-policy-moment.v1", "operator_id": K.OPERATOR, "policy_identity": J.policy_identity(own["choices"]),
                 "gamma": F(1), "time_unit_price": K.TIME_PRICE, "beta": own["beta"],
                 "node_order": own["node_order"], "directions": graph["directions"],
                 "fixed_h_beta_mu": True, "max_differentiated": False,
                 "primitive_derivative_scope": "total shared-theta at fixed history, consumed once"}.items():
        R.equal(saved[k], v, "moment." + k)
    R.need(set(saved["nodes"]) == set(graph["nodes"]), "ALL_MOMENT_NODES", "moment")
    beta, h, gamma = own["beta"], graph["h"], own["gamma"]
    tangents = {}
    for key in own["node_order"]:
        a, kept = selected(graph, own, key)
        record = saved["nodes"][key]
        if a["kind"] == "stop":
            ds = tuple(R.pt(a["dquality"][j] - a["dstop_fee"][j]) for j in range(3))
            detail = {"quality_jvp": a["dquality"], "fee_jvp": a["dstop_fee"]}
        elif a["kind"] == "reset":
            child = tangents[a["child"]]
            ds = tuple(R.minus(child[j], R.pt(a["dreset_fee"][j])) for j in range(3))
            detail = {"child": a["child"], "child_jvp": child, "fee_jvp": a["dreset_fee"],
                      "discount": O, "origin_path_scope": "Included in child primitives' total history JVP; do not add again"}
        else:
            p, atoms = a["p"], a["atoms"]
            v = net(own, a)
            span = positive(v, beta, key)
            mean = R.total(R.scale(p[i], v[i]) for i in range(4))
            second = R.total(R.scale(p[i], R.square(v[i])) for i in range(4))
            raw_var = R.minus(second, R.square(mean))
            variance = R.box((max(Z, raw_var[0]), raw_var[1]))
            root = record["detail"]["S_root"]
            if beta == 0:
                R.equal(root, None, key + ".beta0_no_root")
                S, signed = None, mean
            else:
                operand = R.plus(R.pt(O), R.scale(O / h, variance))
                S = R.root_saved(root, operand, "moment/" + a["id"], key + ".root")
                signed = R.minus(mean, R.scale(beta * h, R.minus(S, R.pt(O))))
            original_G = (R.E.rational(kept["risk"]["value"]["lower"], key),
                          R.E.rational(kept["risk"]["value"]["upper"], key))
            value_join = R.meet(signed, original_G)
            directions, ds_list = [], []
            for j in range(3):
                dp = tuple(atom["dp"][j] for atom in atoms)
                R.need(sum(dp, Z) == 0, "LAW_SIMPLEX_DIRECTION", key)
                dv = tuple(R.minus(tangents[atom["child"]][j], R.pt(atom["dpost_fee"][j])) for atom in atoms)
                dm, d2 = R.pt(Z), R.pt(Z)
                for i in range(4):
                    dm = R.plus(dm, R.plus(R.scale(dp[i], v[i]), R.scale(p[i], dv[i])))
                    d2 = R.plus(d2, R.plus(R.scale(dp[i], R.square(v[i])), R.scale(2 * p[i], R.product(v[i], dv[i]))))
                dw = R.minus(d2, R.scale(F(2), R.product(mean, dm)))
                dg = dm if beta == 0 else R.minus(dm, R.scale(beta / 2, R.ratio(dw, S)))
                value = R.minus(R.scale(gamma, dg), R.pt(a["dpre_fee"][j]))
                ds_list.append(value)
                directions.append({"axis": j, "dp": dp, "dnet": dv, "dm": dm, "dsecond": d2,
                                   "dvariance": dw, "drisk": dg, "dvalue": value})
            ds = tuple(ds_list)
            detail = {"p": p, "net_boxes": v, "span_upper": span, "mean": mean,
                      "second_moment": second, "variance_raw": raw_var, "variance": variance,
                      "S": S, "S_root": root, "signed_value": signed,
                      "Gplus_value_intersection": value_join, "directions": tuple(directions)}
        R.equal(record, {"node": key, "action": a["label"], "kind": a["kind"],
                        "own_value": own["rows"][key]["value"], "jvp": ds, "detail": detail}, key + ".moment")
        tangents[key] = ds
    root = tuple(R.total(R.scale(r["mu"], R.minus(tangents[r["root"]][j], R.pt(r["dsetup_fee"][j])))
                         for r in graph["requests"]) for j in range(3))
    R.equal(saved["gradient"], root, "moment.root_gradient")
    return root


def verify_seeds(values, p, h, beta, saved, label):
    span = positive(values, beta, label)
    mean = R.total(R.scale(p[i], values[i]) for i in range(4))
    terms = []
    for j in range(4):
        for i in range(j):
            terms.append(R.scale(p[i] * p[j], R.square(R.minus(values[i], values[j]))))
    variance = R.total(terms)
    root = saved["S_root"]
    if beta == 0:
        R.equal(root, None, label + ".beta0_no_root")
        S, qraw, psi = None, tuple(R.pt(x) for x in p), tuple(values)
    else:
        S = R.root_saved(root, R.plus(R.pt(O), R.scale(O / h, variance)), "reverse/" + label, label + ".root")
        centered_values = tuple(R.minus(v, mean) for v in values)
        qraw = tuple(R.scale(p[i], R.minus(R.pt(O), R.scale(beta, R.ratio(centered_values[i], S)))) for i in range(4))
        psi = tuple(R.minus(values[i], R.scale(beta / 2, R.ratio(R.square(centered_values[i]), S))) for i in range(4))
    q = tuple(R.meet(qraw[i], (p[i] * (1 - beta * span), min(O, p[i] * (1 + beta * span)))) for i in range(4))
    R.need(sum(x[0] for x in q) <= 1 <= sum(x[1] for x in q), "Q_NORMALIZATION_BOX", label)
    mean_psi = R.total(R.scale(p[i], psi[i]) for i in range(4))
    centered = tuple(R.minus(x, mean_psi) for x in psi)
    expected = {"p": p, "net_boxes": values, "span_upper": span, "mean": mean,
                "pairwise_variance": variance, "S": S, "S_root": root, "q_raw": qraw,
                "q": q, "psi": psi, "mean_psi": mean_psi, "centered_psi": centered,
                "density_lower_bound": 1 - beta * span}
    R.equal(saved, expected, label + ".complete_seeds")
    return expected


def verify_reverse(graph, own, saved):
    R.fields(saved, ("schema", "operator_id", "policy_identity", "gamma", "time_unit_price", "beta", "reverse_order", "nodes", "omega", "components",
             "gradient", "fixed_external_mu", "physical_parent_pullback_performed", "scope"), "reverse")
    R.equal(own["kind"], "OWN_POLICY", "reverse.own")
    R.equal(own["operator_id"], K.OPERATOR, "reverse.new_operator")
    R.equal(own["gamma"], F(1), "reverse.no_discount")
    R.need(type(own["choices"]) is dict and set(own["choices"]) == set(graph["nodes"]) and
           all(own["choices"][k] in graph["nodes"][k]["legal_labels"] for k in graph["nodes"]),
           "FULL_FROZEN_FEASIBLE_POLICY", "reverse.policy")
    order = tuple(reversed(own["node_order"]))
    for k, v in {"schema": "ndu.q4.joint-frozen-policy-reverse.v1", "operator_id": K.OPERATOR, "policy_identity": J.policy_identity(own["choices"]),
                 "gamma": F(1), "time_unit_price": K.TIME_PRICE, "beta": own["beta"], "reverse_order": order,
                 "fixed_external_mu": tuple(r["mu"] for r in graph["requests"]),
                 "physical_parent_pullback_performed": False,
                 "scope": "NDU scalar adjoint composed with primitive total history JVPs exactly once"}.items():
        R.equal(saved[k], v, "reverse." + k)
    R.need(set(saved["nodes"]) == set(saved["omega"]) == set(graph["nodes"]),
           "ALL_REVERSE_NODES", "reverse")
    beta, h, gamma = own["beta"], graph["h"], own["gamma"]
    omega = {k: R.pt(Z) for k in own["node_order"]}
    for request in graph["requests"]:
        key = request["root"]
        omega[key] = R.plus(omega[key], R.pt(request["mu"]))
    totals = {k: [R.pt(Z) for _ in range(3)] for k in ("quality", "law", "fee")}
    for request in graph["requests"]:
        for j in range(3):
            totals["fee"][j] = R.plus(totals["fee"][j],
                                      R.pt(-request["mu"] * request["dsetup_fee"][j]))
    for key in order:
        action, unused_kept = selected(graph, own, key)
        w = omega[key]
        edges, seed = [], None
        local = {k: [R.pt(Z) for _ in range(3)] for k in totals}
        kind = action["kind"]
        if kind == "stop":
            for j in range(3):
                local["quality"][j] = R.scale(action["dquality"][j], w)
                local["fee"][j] = R.scale(-action["dstop_fee"][j], w)
        elif kind == "reset":
            child = action["child"]
            before = omega[child]
            omega[child] = R.plus(before, w)
            edges.append({"child": child, "coefficient": R.pt(O), "incoming": w,
                          "before": before, "after": omega[child]})
            for j in range(3):
                local["fee"][j] = R.scale(-action["dreset_fee"][j], w)
        else:
            atoms = action["atoms"]
            seed = verify_seeds(net(own, action), action["p"], h, beta,
                                saved["nodes"][key]["seeds"], action["id"])
            for i, atom in enumerate(atoms):
                child = atom["child"]
                coefficient = R.scale(gamma, seed["q"][i])
                incoming = R.product(w, coefficient)
                before = omega[child]
                omega[child] = R.plus(before, incoming)
                edges.append({"atom_index": i, "child": child, "coefficient": coefficient,
                              "incoming": incoming, "before": before, "after": omega[child]})
            for j in range(3):
                dp = tuple(a["dp"][j] for a in atoms)
                R.need(sum(dp, Z) == 0, "LAW_SIMPLEX_DIRECTION", key)
                law = R.total(R.scale(dp[i], seed["centered_psi"][i]) for i in range(4))
                post = R.total(R.scale(atoms[i]["dpost_fee"][j], seed["q"][i]) for i in range(4))
                local["law"][j] = R.scale(gamma, R.product(w, law))
                local["fee"][j] = R.product(w, R.minus(R.pt(-action["dpre_fee"][j]),
                                                       R.scale(gamma, post)))
        for category in totals:
            for j in range(3):
                totals[category][j] = R.plus(totals[category][j], local[category][j])
        expected = {"node": key, "action": action["label"], "kind": kind,
                    "omega": w, "edges": tuple(edges), "seeds": seed,
                    "parameter_contributions": {k: tuple(v) for k, v in local.items()}}
        R.equal(saved["nodes"][key], expected, key + ".reverse")
    gradient = tuple(R.total(totals[k][j] for k in totals) for j in range(3))
    R.equal(saved["omega"], omega, "reverse.complete_occupancy")
    R.equal(saved["components"], {k: tuple(v) for k, v in totals.items()}, "reverse.components")
    R.equal(saved["gradient"], gradient, "reverse.gradient")
    return gradient
