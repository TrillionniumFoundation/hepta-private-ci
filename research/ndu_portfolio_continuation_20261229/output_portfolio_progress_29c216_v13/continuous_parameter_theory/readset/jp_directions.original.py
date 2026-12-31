"""Fixed-history moment JVP versus q/psi reverse, with outward intervals.

The primitive dp and dquality already are total derivatives at a fixed
history. They are consumed once, with scalar NDU continuation separated.
There is no additional physical-parent pullback in this module.
The new utility gamma is one, never graph["gamma"]. Fixed duration and price
have zero direct tangent; expected-cost law tangents remain in psi and children.
"""
from fractions import Fraction
import q4_boxes as B
from dc_control import validate_graph, PRICE
import dc_contract as K
import jp_contract as J

F = Fraction
Z = F(0)
O = F(1)


def _selected(graph, table, node_id):
    label = table["choices"][node_id]
    a = next(a for a in graph["nodes"][node_id]["actions"] if a["label"] == label)
    kept = next(a for a in table["rows"][node_id]["actions"] if a["action"] == label)
    return a, kept


def _fixed_scope(graph, own):
    order = validate_graph(graph)
    B.need(own["kind"] == "OWN_POLICY" and type(own["choices"]) is dict and set(own["choices"]) == set(graph["nodes"])
           and all(own["choices"][k] in graph["nodes"][k]["legal_labels"] for k in graph["nodes"])
           and own["node_order"] == order and own["beta"] in (F(0), F(1, 2))
           and own["operator_id"] == K.OPERATOR and own["gamma"] == F(1)
           and own["time_unit_price"] == K.TIME_PRICE,
           "One complete reevaluated feasible policy, frozen for derivatives; never differentiate max/hint")
    return order


def _net(own, action):
    return tuple(B.sub(own["rows"][a["child"]]["value"], B.point(a["post_fee"]))
                 for a in action["atoms"])


def _positive_span(values, beta):
    span = max(v[1] for v in values) - min(v[0] for v in values)
    B.need(span <= F(803, 800) and 1 - beta * span >= F(797, 1600),
           "Actual full net-child box admits positive signed risk density")
    return span


def moment_jvp(graph, own, budget, guard=lambda: None):
    """Raw first/second moments, independent of reverse q/psi formulas."""
    order = _fixed_scope(graph, own)
    beta, h, gamma = own["beta"], graph["h"], own["gamma"]
    derivatives, records = {}, {}
    for node_id in order:
        guard()
        action, kept = _selected(graph, own, node_id)
        kind = action["kind"]
        if kind == "stop":
            directions = tuple(B.point(action["dquality"][j] - action["dstop_fee"][j]) for j in range(3))
            detail = {"quality_jvp": action["dquality"], "fee_jvp": action["dstop_fee"]}
        elif kind == "reset":
            child = derivatives[action["child"]]
            directions = tuple(B.sub(child[j], B.point(action["dreset_fee"][j])) for j in range(3))
            detail = {"child": action["child"], "child_jvp": child,
                      "fee_jvp": action["dreset_fee"], "discount": O,
                      "origin_path_scope": "Included in child primitives' total history JVP; do not add again"}
        else:
            p, atoms = action["p"], action["atoms"]
            values = _net(own, action)
            span = _positive_span(values, beta)
            mean = B.total(B.scale(p[i], values[i]) for i in range(4))
            second = B.total(B.scale(p[i], B.square(values[i])) for i in range(4))
            variance_raw = B.sub(second, B.square(mean))
            variance = B.box((max(Z, variance_raw[0]), variance_raw[1]))
            if beta == 0:
                S, root, signed = None, None, mean
            else:
                S, root = B.sqrt_box(B.add(B.point(O), B.scale(O / h, variance)), budget,
                                     "moment/" + action["id"])
                signed = B.sub(mean, B.scale(beta * h, B.sub(S, B.point(O))))
            value_join = B.intersect(signed, B.from_kernel_interval(kept["risk"]["value"]))
            direction_rows = []
            directions_list = []
            for j in range(3):
                dp = tuple(a["dp"][j] for a in atoms)
                B.need(sum(dp, Z) == 0, "Actual parameter law direction is tangent")
                dv = tuple(B.sub(derivatives[a["child"]][j], B.point(a["dpost_fee"][j])) for a in atoms)
                dm = B.total(B.add(B.scale(dp[i], values[i]), B.scale(p[i], dv[i])) for i in range(4))
                dsecond = B.total(B.add(B.scale(dp[i], B.square(values[i])),
                                       B.scale(2 * p[i], B.mul(values[i], dv[i]))) for i in range(4))
                dvariance = B.sub(dsecond, B.scale(F(2), B.mul(mean, dm)))
                drisk = dm if beta == 0 else B.sub(dm, B.scale(beta / 2, B.divide(dvariance, S)))
                dvalue = B.sub(B.scale(gamma, drisk), B.point(action["dpre_fee"][j]))
                directions_list.append(dvalue)
                direction_rows.append({"axis": j, "dp": dp, "dnet": dv, "dm": dm,
                                       "dsecond": dsecond, "dvariance": dvariance,
                                       "drisk": drisk, "dvalue": dvalue})
            directions = tuple(directions_list)
            detail = {"p": p, "net_boxes": values, "span_upper": span,
                      "mean": mean, "second_moment": second, "variance_raw": variance_raw,
                      "variance": variance, "S": S, "S_root": root,
                      "signed_value": signed, "Gplus_value_intersection": value_join,
                      "directions": tuple(direction_rows)}
        derivatives[node_id] = directions
        records[node_id] = {"node": node_id, "action": action["label"], "kind": kind,
                            "own_value": own["rows"][node_id]["value"],
                            "jvp": directions, "detail": detail}
    root = tuple(B.total(B.scale(r["mu"], B.sub(derivatives[r["root"]][j],
                                               B.point(r["dsetup_fee"][j])))
                         for r in graph["requests"]) for j in range(3))
    return {"schema": "ndu.q4.joint-frozen-policy-moment.v1", "operator_id": K.OPERATOR, "policy_identity": J.policy_identity(own["choices"]),
            "gamma": F(1), "time_unit_price": K.TIME_PRICE, "beta": beta, "node_order": order,
            "nodes": records, "gradient": root, "directions": graph["directions"],
            "fixed_h_beta_mu": True, "max_differentiated": False,
            "primitive_derivative_scope": "total shared-theta at fixed history, consumed once"}


def _reverse_seeds(values, p, h, beta, budget, label):
    """Pairwise variance and centered cotangents, not the moment JVP routine."""
    span = _positive_span(values, beta)
    mean = B.total(B.scale(p[i], values[i]) for i in range(4))
    variance = B.total(B.scale(p[i] * p[j], B.square(B.sub(values[i], values[j])))
                       for i in range(4) for j in range(i + 1, 4))
    if beta == 0:
        S, root = None, None
        q_raw = tuple(B.point(x) for x in p)
        psi = tuple(values)
    else:
        S, root = B.sqrt_box(B.add(B.point(O), B.scale(O / h, variance)), budget,
                             "reverse/" + label)
        q_raw = tuple(B.scale(p[i], B.sub(B.point(O),
                      B.scale(beta, B.divide(B.sub(values[i], mean), S)))) for i in range(4))
        psi = tuple(B.sub(values[i], B.scale(beta / 2,
                    B.divide(B.square(B.sub(values[i], mean)), S))) for i in range(4))
    q = tuple(B.intersect(q_raw[i], (p[i] * (1 - beta * span),
                                    min(O, p[i] * (1 + beta * span)))) for i in range(4))
    B.need(sum(x[0] for x in q) <= 1 <= sum(x[1] for x in q), "Probability cotangent sums to one")
    mean_psi = B.total(B.scale(p[i], psi[i]) for i in range(4))
    centered = tuple(B.sub(x, mean_psi) for x in psi)
    return {"p": p, "net_boxes": values, "span_upper": span, "mean": mean,
            "pairwise_variance": variance, "S": S, "S_root": root,
            "q_raw": q_raw, "q": q, "psi": psi, "mean_psi": mean_psi,
            "centered_psi": centered, "density_lower_bound": 1 - beta * span}


def reverse(graph, own, budget, guard=lambda: None):
    order = _fixed_scope(graph, own)
    beta, h, gamma = own["beta"], graph["h"], own["gamma"]
    omega = {k: B.point(Z) for k in order}
    for r in graph["requests"]:
        omega[r["root"]] = B.add(omega[r["root"]], B.point(r["mu"]))
    components = {name: [B.point(Z) for _ in range(3)] for name in ("quality", "law", "fee")}
    for r in graph["requests"]:
        for j in range(3):
            components["fee"][j] = B.add(components["fee"][j], B.point(-r["mu"] * r["dsetup_fee"][j]))
    records = {}
    for node_id in reversed(order):
        guard()
        action, kept = _selected(graph, own, node_id)
        w, kind = omega[node_id], action["kind"]
        edges, seed = [], None
        local = {name: [B.point(Z) for _ in range(3)] for name in components}
        if kind == "stop":
            for j in range(3):
                local["quality"][j] = B.scale(action["dquality"][j], w)
                local["fee"][j] = B.scale(-action["dstop_fee"][j], w)
        elif kind == "reset":
            child = action["child"]
            before = omega[child]
            omega[child] = B.add(before, w)
            edges.append({"child": child, "coefficient": B.point(O), "incoming": w,
                          "before": before, "after": omega[child]})
            for j in range(3):
                local["fee"][j] = B.scale(-action["dreset_fee"][j], w)
        else:
            atoms = action["atoms"]
            seed = _reverse_seeds(_net(own, action), action["p"], h, beta, budget, action["id"])
            for i, atom in enumerate(atoms):
                child = atom["child"]
                coefficient = B.scale(gamma, seed["q"][i])
                incoming = B.mul(w, coefficient)
                before = omega[child]
                omega[child] = B.add(before, incoming)
                edges.append({"atom_index": i, "child": child, "coefficient": coefficient,
                              "incoming": incoming, "before": before, "after": omega[child]})
            for j in range(3):
                dp = tuple(a["dp"][j] for a in atoms)
                B.need(sum(dp, Z) == 0, "Full centered law chain on simplex tangent")
                law = B.total(B.scale(dp[i], seed["centered_psi"][i]) for i in range(4))
                post = B.total(B.scale(atoms[i]["dpost_fee"][j], seed["q"][i]) for i in range(4))
                local["law"][j] = B.scale(gamma, B.mul(w, law))
                local["fee"][j] = B.mul(w, B.sub(B.point(-action["dpre_fee"][j]), B.scale(gamma, post)))
        for name in components:
            for j in range(3):
                components[name][j] = B.add(components[name][j], local[name][j])
        records[node_id] = {"node": node_id, "action": action["label"], "kind": kind,
                            "omega": w, "edges": tuple(edges), "seeds": seed,
                            "parameter_contributions": {k: tuple(v) for k, v in local.items()}}
    gradient = tuple(B.total(components[name][j] for name in components) for j in range(3))
    return {"schema": "ndu.q4.joint-frozen-policy-reverse.v1", "operator_id": K.OPERATOR, "policy_identity": J.policy_identity(own["choices"]),
            "gamma": F(1), "time_unit_price": K.TIME_PRICE, "beta": beta, "reverse_order": tuple(reversed(order)),
            "nodes": records, "omega": omega, "components": {k: tuple(v) for k, v in components.items()},
            "gradient": gradient, "fixed_external_mu": tuple(r["mu"] for r in graph["requests"]),
            "physical_parent_pullback_performed": False,
            "scope": "NDU scalar adjoint composed with primitive total history JVPs exactly once"}
