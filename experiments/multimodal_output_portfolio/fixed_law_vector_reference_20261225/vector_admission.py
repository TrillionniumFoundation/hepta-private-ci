"""Whole-tree identity, support and Bayes admission before any implicit kernel."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from types import MappingProxyType
from vector_contracts import (Continue, ETA, Family, MAX_DEPTH, MAX_NODES, Model,
                              Node, PROFILE, Stop, exact, identity)

BOX = (-0.35, 1.0)


def model_payload(model):
    def action(a):
        if type(a) is Stop:
            return {"kind": "stop", "id": a.action_id, "work": a.work,
                    "moments": [(k, str(v)) for k, v in a.moments]}
        return {"kind": "continue", "id": a.action_id, "work": a.work,
                "children": a.children,
                "probabilities": [(k, [str(p) for p in row]) for k, row in a.probabilities],
                "cost_factors": [str(v) for v in a.cost_factors],
                "features_f64": [v.hex() for v in a.features],
                "current_ndu_fee_f64": a.current_ndu_fee.hex()}
    return {"profile": PROFILE, "root": model.root, "semantics": model.semantics,
            "law_ids": model.family.law_ids, "law_digests": model.family.law_digests,
            "initial_weights": [(k, str(v)) for k, v in model.family.initial_weights],
            "nodes": [{"id": n.node_id, "active": n.active_ids,
                       "actions": [action(a) for a in n.actions]} for n in model.nodes]}


def model_identity(model):
    raw = json.dumps(model_payload(model), sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode()
    return hashlib.sha256(b"hepta.fixed-law-vector.model.v1\0" + raw).hexdigest()


def representable_probability(p):
    for value in (p, 1-p):
        if value > 0 and float(value) == 0.0:
            raise FloatingPointError("A positive nominal event underflows binary64")
    return p


def terminal_ce(moment):
    moment = exact(moment, "nominal complete terminal moment", positive=True)
    try:
        value = float(moment)
        if not math.isfinite(value) or value <= 0:
            raise FloatingPointError("Nominal terminal moment is not representable")
        result = -math.log(value)/ETA
    except (ValueError, OverflowError) as error:
        raise FloatingPointError("Nominal terminal CE is not representable") from error
    if not BOX[0] <= result <= BOX[1]:
        raise ValueError("Nominal terminal CE lies outside the inherited child box")
    return result


@dataclass(frozen=True)
class History:
    node_id: str
    path: tuple
    active_ids: tuple
    joint_weights: tuple
    nominal_mass: Fraction
    nominal_weights: tuple
    zero_nominal_extension: bool


@dataclass(frozen=True)
class Admitted:
    model: Model
    model_id: str
    nodes: object
    histories: object
    nominal_probabilities: object
    terminal_values: object


def admit(model):
    if (type(model) is not Model or type(model.family) is not Family
            or type(model.nodes) is not tuple or not 1 <= len(model.nodes) <= MAX_NODES
            or any(type(n) is not Node for n in model.nodes)
            or model.semantics != "same_request_fixed_complete_law_net_terminal_ce_eta4"):
        raise ValueError("The bounded fixed-request model contract is required")
    identity(model.root, "root")
    nodes = {n.node_id: n for n in model.nodes}
    if len(nodes) != len(model.nodes) or model.root not in nodes:
        raise ValueError("Duplicate node or absent root")
    histories, probabilities, terminals = {}, {}, {}

    def visit(node_id, active_ids, joint, path):
        if len(path) > MAX_DEPTH or node_id not in nodes or node_id in histories:
            raise ValueError("Excess depth, missing child, cycle or merged public history")
        node = nodes[node_id]
        if node.active_ids != active_ids:
            raise ValueError("Child law order/support differs from its actual parent support")
        mass = exact(sum(joint.values(), Fraction(0)), "nominal history mass")
        weights = ({k: exact(joint[k]/mass, "conditional nominal weight") for k in active_ids}
                   if mass else {k: Fraction(1, len(active_ids)) for k in active_ids})
        histories[node_id] = History(node_id, path, active_ids,
            tuple((k, joint[k]) for k in active_ids), mass,
            tuple((k, weights[k]) for k in active_ids), mass == 0)
        for a in node.actions:
            rows = a.moments if type(a) is Stop else a.probabilities
            if tuple(k for k, _ in rows) != active_ids:
                raise ValueError("Every action must carry exactly the same ordered active laws")
            if type(a) is Stop:
                nominal = exact(sum((weights[k]*v for k, v in a.moments), Fraction(0)),
                                "mixed terminal moment", positive=True)
                terminals[node_id, a.action_id] = terminal_ce(nominal)
                continue
            row_map = dict(a.probabilities)
            nominal = tuple(exact(sum((weights[k]*row_map[k][e] for k in active_ids),
                                      Fraction(0)), "nominal event") for e in (0, 1))
            if sum(nominal) != 1:
                raise ValueError("Conditional nominal law is not normalized")
            representable_probability(nominal[1])
            probabilities[node_id, a.action_id] = nominal
            for event, child in enumerate(a.children):
                child_ids = tuple(k for k in active_ids if row_map[k][event] > 0)
                if (child is None) != (not child_ids):
                    raise ValueError("A risk-possible event must have a child, including nominal-zero events")
                if child_ids:
                    child_joint = {k: exact(joint[k]*row_map[k][event], "history joint mass")
                                   for k in child_ids}
                    visit(child, child_ids, child_joint, path + ((a.action_id, event),))

    visit(model.root, model.family.law_ids, dict(model.family.initial_weights), ())
    if set(histories) != set(nodes):
        raise ValueError("Unreachable declared histories are not accepted")
    return Admitted(model, model_identity(model), MappingProxyType(nodes),
        MappingProxyType(histories), MappingProxyType(probabilities), MappingProxyType(terminals))
