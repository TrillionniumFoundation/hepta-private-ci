"""Exact synthetic physical primitives for c76f2cf section 8.

This module constructs a full history tree and three coordinate JVPs.
It contains no G+ evaluator, adjoint, optimizer, native/model call or runtime owner.
Importing it does not construct a graph. Call build_graph only in an admitted run.
"""
from fractions import Fraction
import json

F = Fraction
SCHEMA = "ndu.four-coordinate.physical-history-graph.v1"
OPERATOR = "ndu.output-control.finite-h-fuel.Gplus-gamma.fixed-mu.v1"
CONTRACT_GIT = "c76f2cf94c78097c98bd444b81e77aac9eee6761"
POSITIVITY_THEORY_GIT = "115b006ff244a1fc960443049a5fc3444a7d87e8"
FIXED_INPUTS_SHA256 = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"
COORDINATES = ("T", "I", "A", "V")
PARAMETERS = ("theta1", "theta2", "theta3")
ACTIONS = ("A", "B")
H = F(1, 4)
RHO = F(1)
GAMMA = F(4, 5)
BETA = F(1, 2)
BETA_CONTROL = F(0)
PRICE = F(1, 2000)
INITIAL_N = 2
INITIAL_K = 1
INITIAL_BUDGET = 8
MAX_PARAMETER_BITS = 64
MAX_RATIONAL_BITS = 512
MAX_WIRE_BYTES = 32 * 1024 * 1024
ZERO = F(0)
ONE = F(1)
ZERO3 = (ZERO, ZERO, ZERO)
ZERO4 = (ZERO, ZERO, ZERO, ZERO)
ZERO34 = (ZERO4, ZERO4, ZERO4)
ORIGIN_SIGNS = (1, -1, 1, -1)
RAW0 = (
    (F(1, 4), F(1, 4), F(1, 4), F(1, 4)),
    (F(1, 2), F(1, 4), F(1, 2), F(1, 4)),
)
MU = (F(1, 2), F(1, 2))
ATOMS = ((0, 0, 0, 0), (1, 0, 1, 0),
         (0, 1, 0, 1), (1, 1, 1, 1))
P_MINUS = (F(1, 8), F(3, 8), F(3, 8), F(1, 8))
P_PLUS = (F(3, 8), F(1, 8), F(1, 8), F(3, 8))
LAW_DELTA = (F(1, 4), -F(1, 4), -F(1, 4), F(1, 4))
EXPECTED_COUNTS = {
    "requests": 2, "nodes": 564, "actions": 814,
    "stop_actions": 564, "reset_actions": 146,
    "flow_actions": 104, "atoms": 416,
    "nonstop_edges": 562,
    "own_reachable_nodes": 28, "own_stop_actions": 20,
    "own_reset_actions": 2, "own_flow_actions": 6, "own_atoms": 24,
}
PER_REQUEST_COUNTS = {
    "nodes": 282, "actions": 407, "stop_actions": 282,
    "reset_actions": 73, "flow_actions": 52, "atoms": 208,
    "nonstop_edges": 281, "own_reachable_nodes": 14,
    "own_stop_actions": 10, "own_reset_actions": 1,
    "own_flow_actions": 3, "own_atoms": 12,
}


def _check_fraction(value, bits=MAX_RATIONAL_BITS):
    if type(value) is not F:
        raise TypeError("Exact Fraction required; no int/bool/float coercion")
    if value.denominator <= 0:
        raise ValueError("Positive denominator required")
    if max(abs(value.numerator).bit_length(),
           value.denominator.bit_length()) > bits:
        raise ValueError("Rational word cap exceeded")
    return value


def _check_theta(theta):
    if type(theta) is not tuple or len(theta) != 3:
        raise TypeError("theta must be a tuple of three exact Fractions")
    for value in theta:
        _check_fraction(value, MAX_PARAMETER_BITS)
        if not -ONE <= value <= ONE:
            raise ValueError("theta outside the registered box")
    return theta


def _check_vector(vector):
    if type(vector) is not tuple or len(vector) != 4:
        raise TypeError("Four-coordinate tuple required")
    for value in vector:
        _check_fraction(value)
        if not ZERO <= value <= ONE:
            raise ValueError("Physical state outside [0,1]^4")


def _check_jvp(tangent):
    if type(tangent) is not tuple or len(tangent) != 3:
        raise TypeError("Direction-major tuple of three JVPs required")
    for row in tangent:
        if type(row) is not tuple or len(row) != 4:
            raise TypeError("Each physical JVP must have four coordinates")
        for value in row:
            _check_fraction(value)


def _origin(request_index, theta):
    raw = RAW0[request_index]
    origin = tuple(raw[m] + theta[0] * F(ORIGIN_SIGNS[m], 32)
                   for m in range(4))
    tangent = (tuple(F(s, 32) for s in ORIGIN_SIGNS), ZERO4, ZERO4)
    _check_vector(origin)
    return origin, tangent


def _exposure(label, theta):
    if label not in ACTIONS:
        raise ValueError("Unknown exposure action")
    base = ((F(3, 8), F(1, 8), F(3, 8), F(1, 8))
            if label == "A" else
            (F(1, 8), F(3, 8), F(1, 8), F(3, 8)))
    sign = ORIGIN_SIGNS if label == "A" else tuple(-s for s in ORIGIN_SIGNS)
    alpha = tuple(base[m] + theta[2] * F(sign[m], 32) for m in range(4))
    dalpha = (ZERO4, ZERO4, tuple(F(s, 32) for s in sign))
    if sum(alpha, ZERO) != ONE:
        raise ValueError("Exposure normalization")
    if any(not F(3, 32) <= x <= F(13, 32) for x in alpha):
        raise ValueError("Exposure box")
    return alpha, dalpha


def _law(label, z, dz, theta):
    selected = (0, 2) if label == "A" else (1, 3)
    t = F(1, 4) + (z[selected[0]] + z[selected[1]]) / 4 + theta[1] / 32
    dt = tuple((dz[j][selected[0]] + dz[j][selected[1]]) / 4
               + (F(1, 32) if j == 1 else ZERO) for j in range(3))
    p = tuple(P_MINUS[i] + t * LAW_DELTA[i] for i in range(4))
    dp = tuple(tuple(dt[j] * LAW_DELTA[i] for i in range(4)) for j in range(3))
    if not F(7, 32) <= t <= F(25, 32):
        raise ValueError("Mixture parameter box")
    if sum(p, ZERO) != ONE or any(x < F(23, 128) for x in p):
        raise ValueError("Complete positive joint law")
    if any(sum(row, ZERO) != ZERO for row in dp):
        raise ValueError("Law JVP must be tangent to the simplex")
    return selected, t, dt, p, dp


def _transition(z, dz, alpha, dalpha, atom):
    child_z = tuple((ONE - alpha[m]) * z[m] + alpha[m] * atom[m]
                    for m in range(4))
    child_dz = tuple(
        tuple((ONE - alpha[m]) * dz[j][m]
              + dalpha[j][m] * (F(atom[m]) - z[m])
              for m in range(4)) for j in range(3))
    _check_vector(child_z)
    _check_jvp(child_dz)
    # raw'=z' is one physical calculation, not a second independent simulator.
    return child_z, child_dz


def _quality(raw, draw):
    quality = -ONE + sum(raw, ZERO) / 4
    dquality = tuple(sum(draw[j], ZERO) / 4 for j in range(3))
    if not -ONE <= quality <= ZERO:
        raise ValueError("Synthetic terminal quality range")
    return quality, dquality


def _clock(n):
    return {
        "elapsed": (INITIAL_N - n) * H,
        "remaining": n * H,
        "flow_count": INITIAL_N - n,
        "elapsed_jvp": ZERO3,
        "remaining_jvp": ZERO3,
    }


def _fixed_choice(history):
    if history == ():
        return "A"
    if history == (("flow", "A", 0),):
        return "B"
    if history == (("flow", "A", 3),):
        return "reset"
    if history == (("flow", "A", 3), ("reset",)):
        return "B"
    return "stop"


def _action_id(node_id, label):
    return node_id + "::" + label


def _require_state(n, k, b, z, dz, raw, draw):
    if any(type(x) is not int for x in (n, k, b)):
        raise TypeError("Integer n/k/b; bool is forbidden")
    if not 0 <= n <= INITIAL_N or not 0 <= k <= INITIAL_K or not 1 <= b <= 8:
        raise ValueError("Registered n/k/b domain")
    _check_vector(z)
    _check_vector(raw)
    _check_jvp(dz)
    _check_jvp(draw)


def build_graph(theta):
    """Return both complete history trees at one shared exact theta.

    All three coordinate JVPs refer to this same theta and this same history.
    Nominal probabilities are physical law, never risk q. No risk value is solved.
    """
    theta = _check_theta(theta)
    nodes = {}
    node_order = []
    requests = []

    def visit(request_index, node_id, history, parent, n, k, b,
              origin, dorigin, z, dz, raw, draw):
        _require_state(n, k, b, z, dz, raw, draw)
        if node_id in nodes:
            raise ValueError("History collision; state-value merging is forbidden")
        if len(node_order) >= EXPECTED_COUNTS["nodes"]:
            raise ValueError("Complete-tree node cap exceeded")
        request_id = "x" + str(request_index)
        quality, dquality = _quality(raw, draw)
        node = {
            "id": node_id, "request_id": request_id,
            "request_index": request_index, "parameter_ref": "shared_theta",
            "parent": parent, "history": history,
            "n": n, "k": k, "b": b, "rank": 2 * n + k,
            "clock": _clock(n), "reset_count": INITIAL_K - k,
            "origin_id": request_id + "/origin",
            "origin": origin, "dorigin": dorigin,
            "z": z, "dz": dz, "raw": raw, "draw": draw,
            "spent_resource_units": INITIAL_BUDGET - b,
            "paid_undiscounted_fees": (INITIAL_BUDGET - b) * PRICE,
            "actions": (),
        }
        nodes[node_id] = node
        node_order.append(node_id)
        actions = [{
            "id": _action_id(node_id, "stop"), "label": "stop", "kind": "stop",
            "quality": quality, "dquality": dquality,
            "stop_fee": PRICE, "dstop_fee": ZERO3,
            "resource_units": 1, "budget_after": b - 1,
            "clock_after": _clock(n), "child": None,
        }]

        if k > 0:
            if b - 1 < 1:
                raise ValueError("Registered Reset cannot complete Stop")
            child_id = node_id + "/reset"
            reset = {
                "id": _action_id(node_id, "reset"),
                "label": "reset", "kind": "reset", "child": child_id,
                "reset_fee": PRICE, "dreset_fee": ZERO3,
                "resource_units": 1, "discount": ONE,
                "n_after": n, "k_after": k - 1, "budget_after": b - 1,
                "clock_after": _clock(n),
                "origin_id": request_id + "/origin",
                "z_before": z, "dz_before": dz,
                "z_after": origin, "dz_after": dorigin,
                "raw_before": raw, "draw_before": draw,
                "raw_after": raw, "draw_after": draw,
                "parameter_ref": "shared_theta",
            }
            actions.append(reset)
            visit(request_index, child_id, history + (("reset",),),
                  {"node": node_id, "action": reset["id"],
                   "kind": "reset", "atom_index": None},
                  n, k - 1, b - 1, origin, dorigin,
                  origin, dorigin, raw, draw)

        if n > 0:
            for label in ACTIONS:
                alpha, dalpha = _exposure(label, theta)
                selected, mixture, dmixture, probabilities, dp = _law(
                    label, z, dz, theta)
                flow = {
                    "id": _action_id(node_id, label),
                    "label": label, "kind": "flow", "discount": GAMMA,
                    "pre_fee": PRICE, "dpre_fee": ZERO3,
                    "pre_resource_units": 1, "budget_after_pre": b - 1,
                    "time_increment": H, "dtime_increment": ZERO3,
                    "alpha": alpha, "dalpha": dalpha,
                    "selected_coordinates": selected,
                    "mixture_parameter": mixture, "mixture_jvp": dmixture,
                    "p": probabilities, "p_jvp": dp,
                    "law_kind": "physical_joint_conditional_law",
                    "law_input": {
                        "z": z, "dz": dz, "theta2": theta[1],
                        "theta2_jvp": (ZERO, ONE, ZERO),
                    },
                    "physical_input": {
                        "z": z, "dz": dz, "alpha": alpha, "dalpha": dalpha,
                    },
                    "parameter_ref": "shared_theta", "atoms": (),
                }
                atom_records = []
                for atom_index, atom in enumerate(ATOMS):
                    post_units = 2 if atom_index == 3 else 1
                    child_budget = b - 1 - post_units
                    if child_budget < 1:
                        raise ValueError("Registered Flow atom cannot complete Stop")
                    child_id = node_id + "/" + label + "/e" + str(atom_index)
                    child_z, child_dz = _transition(z, dz, alpha, dalpha, atom)
                    record = {
                        "id": "e" + str(atom_index), "index": atom_index,
                        "bits": atom,
                        "p": probabilities[atom_index],
                        "dp": tuple(dp[j][atom_index] for j in range(3)),
                        "post_fee": post_units * PRICE, "dpost_fee": ZERO3,
                        "post_resource_units": post_units,
                        "budget_after": child_budget,
                        "n_after": n - 1, "k_after": k,
                        "clock_after": _clock(n - 1), "child": child_id,
                        "physical_output": {
                            "z": child_z, "dz": child_dz,
                            "raw": child_z, "draw": child_dz,
                        },
                    }
                    atom_records.append(record)
                    visit(request_index, child_id,
                          history + (("flow", label, atom_index),),
                          {"node": node_id, "action": flow["id"],
                           "kind": "flow", "atom_index": atom_index},
                          n - 1, k, child_budget, origin, dorigin,
                          child_z, child_dz, child_z, child_dz)
                flow["atoms"] = tuple(atom_records)
                actions.append(flow)
        node["actions"] = tuple(actions)
        node["legal_labels"] = tuple(action["label"] for action in actions)
        node["visible_state"] = {
            "request_id": request_id, "history": history,
            "n": n, "k": k, "b": b, "clock": _clock(n),
            "z": z, "raw": raw, "origin": origin,
            "legal_labels": node["legal_labels"],
        }
        choice = _fixed_choice(history)
        if choice not in node["legal_labels"]:
            raise ValueError("Fixed own-policy action not legal")
        node["fixed_own_choice"] = choice

    for request_index in range(2):
        origin, dorigin = _origin(request_index, theta)
        request_id = "x" + str(request_index)
        root = request_id + "/root"
        requests.append({
            "id": request_id, "index": request_index, "mu": MU[request_index],
            "dmu": ZERO3, "parameter_ref": "shared_theta",
            "raw0": RAW0[request_index], "draw0": ZERO34,
            "origin_id": request_id + "/origin",
            "origin": origin, "dorigin": dorigin, "root": root,
            "setup_fee": ZERO, "dsetup_fee": ZERO3, "setup_resource_units": 0,
        })
        visit(request_index, root, (), None, INITIAL_N, INITIAL_K,
              INITIAL_BUDGET, origin, dorigin, origin, dorigin,
              RAW0[request_index], ZERO34)

    choices = {node_id: nodes[node_id]["fixed_own_choice"] for node_id in node_order}
    reachable = []

    def follow(node_id):
        if node_id in reachable:
            raise ValueError("Own-history tree unexpectedly merged")
        reachable.append(node_id)
        chosen = tuple(a for a in nodes[node_id]["actions"]
                       if a["label"] == choices[node_id])
        if len(chosen) != 1:
            raise ValueError("Exactly one selected legal action required")
        action = chosen[0]
        if action["kind"] == "reset":
            follow(action["child"])
        elif action["kind"] == "flow":
            for atom in action["atoms"]:
                follow(atom["child"])

    for request in requests:
        follow(request["root"])

    counts = {"requests": len(requests), "nodes": len(nodes), "actions": 0,
              "stop_actions": 0, "reset_actions": 0, "flow_actions": 0,
              "atoms": 0, "nonstop_edges": 0,
              "own_reachable_nodes": len(reachable), "own_stop_actions": 0,
              "own_reset_actions": 0, "own_flow_actions": 0, "own_atoms": 0}
    per_request = []
    for request in requests:
        per = {name: 0 for name in PER_REQUEST_COUNTS}
        for node_id in node_order:
            node = nodes[node_id]
            if node["request_id"] != request["id"]:
                continue
            per["nodes"] += 1
            for action in node["actions"]:
                kind = action["kind"]
                counts["actions"] += 1
                per["actions"] += 1
                counts[kind + "_actions"] += 1
                per[kind + "_actions"] += 1
                if kind == "reset":
                    counts["nonstop_edges"] += 1
                    per["nonstop_edges"] += 1
                elif kind == "flow":
                    count = len(action["atoms"])
                    if count != 4:
                        raise ValueError("Full joint row requires four atoms")
                    counts["atoms"] += count
                    per["atoms"] += count
                    counts["nonstop_edges"] += count
                    per["nonstop_edges"] += count
            if node_id in reachable:
                per["own_reachable_nodes"] += 1
                selected = next(a for a in node["actions"]
                                if a["label"] == choices[node_id])
                key = "own_" + selected["kind"] + "_actions"
                counts[key] += 1
                per[key] += 1
                if selected["kind"] == "flow":
                    count = len(selected["atoms"])
                    counts["own_atoms"] += count
                    per["own_atoms"] += count
        if per != PER_REQUEST_COUNTS:
            raise ValueError("Per-request full-history structural counts")
        per_request.append({"request_id": request["id"], "counts": per})
    if counts != EXPECTED_COUNTS:
        raise ValueError("Complete two-request structural counts")

    return {
        "schema": SCHEMA, "operator_id": OPERATOR,
        "mathematical_contract_git": CONTRACT_GIT,
        "positivity_theory_git": POSITIVITY_THEORY_GIT,
        "fixed_inputs_sha256": FIXED_INPUTS_SHA256,
        "jvp_convention": "total shared-theta derivatives at fixed history; direction-major",
        "reference_model_only": True,
        "coordinates": COORDINATES, "directions": PARAMETERS,
        "parameters": {"shared_theta": theta},
        "h": H, "rho": RHO, "gamma": GAMMA,
        "beta_primary": BETA, "beta_control": BETA_CONTROL, "price": PRICE,
        "initial_n": INITIAL_N, "initial_k": INITIAL_K,
        "initial_budget": INITIAL_BUDGET,
        "root_aggregation": "fixed_external_expectation",
        "requests": tuple(requests), "node_order": tuple(node_order), "nodes": nodes,
        "fixed_own_policy": {
            "id": "registered_history_policy_c76f_Q4",
            "choices": choices, "reachable_nodes": tuple(reachable),
            "visibility": "past history only; no value/quality lookup",
        },
        "counts": counts, "per_request_counts": tuple(per_request),
        "graph_build_scope": "complete history tree; no equal-value merge",
        "risk_values_computed": False, "reverse_computed": False,
    }


def graph_to_wire(graph):
    """Explicit reversible Fraction tagging, never json default=str.

    Tuples become JSON arrays. Fractions become {"q": ["numerator","denominator"]}.
    All integer counters remain small exact JSON integers. This is only encoding;
    an independent consumer must check the registered graph schema and relations.
    """
    def encode(value):
        if type(value) is F:
            _check_fraction(value)
            return {"q": [str(value.numerator), str(value.denominator)]}
        if value is None or type(value) is bool or type(value) is str:
            return value
        if type(value) is int:
            if not -(1 << 31) <= value < (1 << 31):
                raise ValueError("Unexpected large untagged integer")
            return value
        if type(value) is tuple:
            return [encode(x) for x in value]
        if type(value) is dict:
            if any(type(key) is not str for key in value):
                raise TypeError("String dictionary keys required")
            return {key: encode(item) for key, item in value.items()}
        raise TypeError("Unsupported graph value; no float/list/object coercion")
    return encode(graph)


def canonical_graph_bytes(graph):
    raw = json.dumps(graph_to_wire(graph), ensure_ascii=True, allow_nan=False,
                     sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
    if len(raw) > MAX_WIRE_BYTES:
        raise ValueError("Complete graph wire cap exceeded; no truncation")
    return raw

