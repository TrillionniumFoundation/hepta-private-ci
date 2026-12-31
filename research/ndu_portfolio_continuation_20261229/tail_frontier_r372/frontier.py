"""Finite DAG reference: exact witnesses, explicit tails, affine inverse only."""
from fractions import Fraction as F
from tail_bounds import interval, scalar, vector, law, lump, transport_from_exact_witness


def multiply_intervals(a, b):
    a, b = interval(a), interval(b)
    corners = tuple(x * y for x in a for y in b)
    return min(corners), max(corners)


def add_intervals(a, b):
    a, b = interval(a), interval(b)
    return a[0] + b[0], a[1] + b[1]


def affine_inverse(risk_interval, cost_interval, gain, offset):
    risk_interval, cost_interval = interval(risk_interval), interval(cost_interval)
    gain, offset = scalar(gain), scalar(offset)
    if gain <= 0:
        raise ValueError("strictly increasing affine inverse required")
    low = gain * (risk_interval[0] - cost_interval[1]) + offset
    high = gain * (risk_interval[1] - cost_interval[0]) + offset
    return low, high


def conditional_mean(root_intervals, weights):
    roots = tuple(interval(v) for v in root_intervals)
    weights = vector(weights)
    if len(roots) != len(weights) or any(w < 0 for w in weights) or sum(weights) != 1:
        raise ValueError("fixed normalized conditional-mean weights required")
    return (sum((w * v[0] for w, v in zip(weights, roots)), F(0)),
            sum((w * v[1] for w, v in zip(weights, roots)), F(0)))


def evaluate(nodes):
    if not nodes or len(nodes) > 4096:
        raise ValueError("nonempty finite DAG within 4096 reference nodes")
    values, records = [], []
    for index, node in enumerate(nodes):
        if node["kind"] == "stop":
            if any(key in node for key in ("edges", "tail", "outer", "threshold", "beta", "delta")):
                raise ValueError("STOP cannot pass through continuation primitives")
            output = interval(node["value"])
            values.append(output)
            records.append({"kind": "stop", "interval": output})
            continue
        if node["kind"] != "continue":
            raise ValueError("fixed STOP or continue policy required")
        known_p, known_y = [], []
        for edge in node["edges"]:
            child = edge["child"]
            if type(child) is not int or not 0 <= child < index:
                raise ValueError("strict complete topological child reference required")
            gamma = interval(edge["gamma"])
            if gamma[0] < 0:
                raise ValueError("nonnegative continuation multiplier required")
            known_p.append(scalar(edge["p"]))
            known_y.append(add_intervals(interval(edge["reward"]),
                                         multiply_intervals(gamma, values[child])))
        tail = node["tail"]
        if not isinstance(tail["envelope_reference"], str) or not tail["envelope_reference"]:
            raise ValueError("explicit external tail-envelope identity required")
        compressed = lump(known_p, known_y, tail["mass"], tail["payoff"])
        risk = transport_from_exact_witness(
            compressed["p"], compressed["lower"], compressed["upper"],
            node["beta"], node["delta"], node.get("threshold"))
        outer = node["outer"]
        if outer["profile"] != "affine_reference":
            raise ValueError("nonlinear h inverse needs a separate verified interval adapter")
        output = affine_inverse(risk["interval"], node["cost"], outer["gain"], outer["offset"])
        values.append(output)
        records.append({"kind": "continue", "interval": output, "compressed": compressed,
                        "risk": risk, "outer_profile": "affine_reference",
                        "external_tail_envelope_verified": False})
    return {"values": values, "nodes": records,
            "scope": "conditional interval theorem; no learned-state or semantic envelope verification",
            "new_ndu_root_solves": 0, "sqrt_calls": 0, "native_model_training_calls": 0}
