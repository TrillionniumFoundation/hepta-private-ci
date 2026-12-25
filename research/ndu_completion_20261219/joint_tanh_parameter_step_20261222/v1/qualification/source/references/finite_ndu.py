"""Declared finite-event recursive utility; no model, network, or continuous limit."""
import itertools
import math
from dataclasses import dataclass

import numpy as np

PARAMETER_NAMES = ("encoder_phi", "text_logit", "image_logit", "feedback_strength",
                   "alpha_raw", "beta_raw", "c_raw")
COST = {"text": 1, "image": 2}
DURATION = {"text": .3, "image": .5}
P_FLOOR = .15
RESOURCE_PENALTY = .1


def driver(y, z, alpha, beta, c):
    return alpha * math.tanh(y) + beta * math.tanh(z) + c


def admit(p, h, alpha, beta):
    if not (0 < p < 1 and h > 0):
        raise ValueError("invalid event probability or duration")
    den_margin = 1 - h * abs(alpha)
    noise_scale = math.sqrt(p * (1 - p) / h)
    edge_margin = min(p, 1 - p) - h * abs(beta) * noise_scale
    if den_margin <= 0:
        raise ValueError("global implicit-root uniqueness contract fails")
    if edge_margin <= 0:
        raise ValueError("global continuation-monotonicity contract fails")
    return den_margin, edge_margin


def unique_root(v_plus, v_minus, p, h, alpha, beta, c):
    """Scalar monotone-equation solve; this alone does NOT admit a controller."""
    if not (0 < p < 1 and h > 0 and h * abs(alpha) < 1):
        raise ValueError("unique-root contract fails")
    mean = p * v_plus + (1 - p) * v_minus
    z = math.sqrt(p * (1 - p) / h) * (v_plus - v_minus)
    bound = h * (abs(alpha) + abs(beta) + abs(c))
    lo, hi = mean - bound, mean + bound
    for iteration in range(100):
        mid = (lo + hi) / 2
        residual = mid - mean - h * driver(mid, z, alpha, beta, c)
        if abs(residual) < 2e-15 or mid == lo or mid == hi:
            return mid, iteration + 1
        if residual > 0:
            hi = mid
        else:
            lo = mid
    raise ArithmeticError("implicit solver did not finish")


def event_operator(v_plus, v_minus, p, h, alpha, beta, c):
    den_margin, edge_margin = admit(p, h, alpha, beta)
    y, iterations = unique_root(v_plus, v_minus, p, h, alpha, beta, c)
    scale = math.sqrt(p * (1 - p) / h)
    delta = v_plus - v_minus
    z = scale * delta
    fy = alpha * (1 - math.tanh(y) ** 2)
    fz = beta * (1 - math.tanh(z) ** 2)
    den = 1 - h * fy
    zp = scale * (1 - 2 * p) / (2 * p * (1 - p)) * delta
    f = driver(y, z, alpha, beta, c)
    partials = {
        "v_plus": (p + h * fz * scale) / den,
        "v_minus": (1 - p - h * fz * scale) / den,
        "p": (delta + h * fz * zp) / den,
        "h": (f - .5 * fz * z) / den,
        "alpha": h * math.tanh(y) / den,
        "beta": h * math.tanh(z) / den,
        "c": h / den,
    }
    residual = y - (p * v_plus + (1 - p) * v_minus) - h * f
    assert partials["v_plus"] >= 0 and partials["v_minus"] >= 0
    assert abs(partials["v_plus"] + partials["v_minus"] - 1 / den) < 1e-12
    return {"y": y, "z": z, "den": den, "partials": partials,
            "p_without_z_normalization": delta / den, "iterations": iterations,
            "residual": residual, "float_residual_bound": abs(residual) / den_margin,
            "admission_den_margin": den_margin, "admission_edge_margin": edge_margin}


def sigmoid(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    exponent = math.exp(value)
    return exponent / (1 + exponent)


@dataclass
class Candidate:
    identifier: str
    modality: str
    quality: float
    gradient: np.ndarray


@dataclass
class State:
    budget: int
    candidates: tuple
    history: tuple


def feasible_actions(state):
    return tuple(action for action in COST if COST[action] <= state.budget)


def valid_delivery(state, identifiers):
    known = {c.identifier: c for c in state.candidates}
    return (1 <= len(identifiers) <= 2 and len(set(identifiers)) == len(identifiers)
            and all(k in known for k in identifiers)
            and len({known[k].modality for k in identifiers}) == len(identifiers))


def stopping_options(state, initial_budget):
    spent = initial_budget - state.budget
    outputs = []
    for candidate in state.candidates:
        outputs.append({"ids": (candidate.identifier,),
                        "value": candidate.quality - RESOURCE_PENALTY * spent,
                        "gradient": candidate.gradient.copy()})
    texts = [c for c in state.candidates if c.modality == "text"]
    images = [c for c in state.candidates if c.modality == "image"]
    for text, image in itertools.product(texts, images):
        gap = text.quality - image.quality
        value = .5 * (text.quality + image.quality) + .18 - .05 * gap * gap
        gradient = (.5 - .1 * gap) * text.gradient + (.5 + .1 * gap) * image.gradient
        outputs.append({"ids": (text.identifier, image.identifier),
                        "value": value - RESOURCE_PENALTY * spent, "gradient": gradient})
    assert outputs and all(valid_delivery(state, o["ids"]) for o in outputs)
    outputs.sort(key=lambda o: (-o["value"], o["ids"]))
    return outputs


def transition(state, action, sign, x, dx, initial_budget):
    if action not in feasible_actions(state):
        raise ValueError("hard-budget action rejected before creating a candidate")
    if sign not in (1, -1):
        raise ValueError("event outcome must be plus or minus")
    spent = initial_budget - state.budget
    if action == "text":
        base, adjustment, coefficient = ((.62, -.01, .10) if sign == 1 else (.12, .02, .10))
    else:
        base, adjustment, coefficient = ((1.04, -.015, .12) if sign == 1 else (.31, .015, .12))
    history = state.history + ((action, sign),)
    identifier = "/".join(a + ("+" if s == 1 else "-") for a, s in history)
    candidate = Candidate(identifier, action, base + adjustment * spent + coefficient * x,
                          coefficient * dx)
    return State(state.budget - COST[action], state.candidates + (candidate,), history)


def event_probability(state, action, theta, x, dx, initial_budget):
    text = max((c for c in state.candidates if c.modality == "text"), key=lambda c: c.quality)
    images = [c for c in state.candidates if c.modality == "image"]
    image = max(images, key=lambda c: c.quality) if images else None
    gap = text.quality - (image.quality if image else 0.)
    dgap = text.gradient - (image.gradient if image else np.zeros(7))
    spent = initial_budget - state.budget
    index = 1 if action == "text" else 2
    enc_coefficient = .7 if action == "text" else -.2
    depth_coefficient = -.1 if action == "text" else .05
    logit = theta[index] + enc_coefficient * x + theta[3] * gap + depth_coefficient * spent
    dl = enc_coefficient * dx + theta[3] * dgap
    dl[index] += 1
    dl[3] += gap
    no_state_chain = dl - theta[3] * dgap
    probability = sigmoid(logit)
    multiplier = (1 - 2 * P_FLOOR) * probability * (1 - probability)
    return P_FLOOR + (1 - 2 * P_FLOOR) * probability, multiplier * dl, multiplier * no_state_chain


def solve(theta, initial_budget=3):
    theta = np.asarray(theta, dtype=float)
    if theta.shape != (7,) or not np.isfinite(theta).all() or type(initial_budget) is not int or not 0 <= initial_budget <= 3:
        raise ValueError("bounded qualification domain only")
    x = math.tanh(theta[0])
    dx = np.zeros(7)
    dx[0] = 1 - x * x
    alpha = .2 + .1 * math.tanh(theta[4])
    beta = .12 * math.tanh(theta[5])
    c = .03 * math.tanh(theta[6])
    da, db, dc = np.zeros(7), np.zeros(7), np.zeros(7)
    da[4] = .1 * (1 - math.tanh(theta[4]) ** 2)
    db[5] = .12 * (1 - math.tanh(theta[5]) ** 2)
    dc[6] = .03 * (1 - math.tanh(theta[6]) ** 2)
    seed = Candidate("seed_text", "text", .22 + .05 * x, .05 * dx)
    nodes = []

    def visit(state):
        stops = stopping_options(state, initial_budget)
        node = {"state": state, "stops": stops, "edges": {}, "value": stops[0]["value"],
                "selected": "stop", "model": (alpha, beta, c)}
        nodes.append(node)
        alternatives = [("stop", stops[0]["value"])]
        for action in feasible_actions(state):
            children = tuple(visit(transition(state, action, sign, x, dx, initial_budget))
                             for sign in (1, -1))
            p, dp, dp_without_feedback = event_probability(state, action, theta, x, dx, initial_budget)
            op = event_operator(children[0]["value"], children[1]["value"],
                                p, DURATION[action], alpha, beta, c)
            d = op["partials"]
            direct = d["p"] * dp + d["alpha"] * da + d["beta"] * db + d["c"] * dc
            node["edges"][action] = {"children": children, "p": p, "dp": dp,
                "dp_without_feedback": dp_without_feedback, "h": DURATION[action],
                "operator": op, "direct_gradient": direct, "driver_gradients": (da, db, dc)}
            alternatives.append((action, op["y"]))
        alternatives.sort(key=lambda item: (-item[1], item[0]))
        node["selected"], node["value"] = alternatives[0]
        node["decision_gap"] = alternatives[0][1] - alternatives[1][1] if len(alternatives) > 1 else None
        node["delivery_gap"] = stops[0]["value"] - stops[1]["value"] if len(stops) > 1 else None
        return node

    root = visit(State(initial_budget, (seed,), ()))
    return {"root": root, "nodes": nodes, "initial_budget": initial_budget, "theta": theta}


def reverse_adjoint(solution, diagnostic=None):
    gradient = np.zeros(7)
    leaves = []
    visits = []

    def visit(node, adjoint, probability):
        state = node["state"]
        visits.append({"history": state.history, "adjoint": adjoint, "probability": probability,
                       "selected": node["selected"], "budget": state.budget})
        if node["selected"] == "stop":
            chosen = node["stops"][0]
            gradient[:] += adjoint * chosen["gradient"]
            leaves.append({"history": state.history, "adjoint": adjoint, "probability": probability,
                           "spent": solution["initial_budget"] - state.budget,
                           "elapsed": sum(DURATION[a] for a, _ in state.history),
                           "delivery": chosen["ids"], "utility": chosen["value"]})
            return
        edge = node["edges"][node["selected"]]
        direct = edge["direct_gradient"].copy()
        partials = edge["operator"]["partials"]
        if diagnostic == "omit_z_probability_normalization":
            direct += (edge["operator"]["p_without_z_normalization"] - partials["p"]) * edge["dp"]
        elif diagnostic == "omit_feedback_state_chain":
            direct += partials["p"] * (edge["dp_without_feedback"] - edge["dp"])
        elif diagnostic is not None:
            raise ValueError("unknown diagnostic")
        gradient[:] += adjoint * direct
        visit(edge["children"][0], adjoint * partials["v_plus"], probability * edge["p"])
        visit(edge["children"][1], adjoint * partials["v_minus"], probability * (1 - edge["p"]))

    visit(solution["root"], 1., 1.)
    assert abs(sum(leaf["probability"] for leaf in leaves) - 1) < 1e-12
    assert all(0 <= leaf["spent"] <= solution["initial_budget"] for leaf in leaves)
    return gradient, leaves, visits


def signature(solution):
    return tuple((node["state"].history, node["selected"], node["stops"][0]["ids"],
                  tuple(c.identifier for c in sorted(node["state"].candidates,
                                                     key=lambda c: (-c.quality, c.identifier))))
                 for node in solution["nodes"])


def root_many(v_plus, v_minus, p, h, alpha, beta, c):
    """Independent vector bisection for exhaustive policy enumeration."""
    admit(p, h, alpha, beta)
    mean = p * v_plus + (1 - p) * v_minus
    z = np.sqrt(p * (1 - p) / h) * (v_plus - v_minus)
    bound = h * (abs(alpha) + abs(beta) + abs(c))
    lo, hi = mean - bound, mean + bound
    for _ in range(72):
        mid = (lo + hi) / 2
        residual = mid - mean - h * (alpha * np.tanh(mid) + beta * np.tanh(z) + c)
        lo = np.where(residual < 0, mid, lo)
        hi = np.where(residual >= 0, mid, hi)
    return (lo + hi) / 2


def enumerate_policy_values(node, all_deliveries=True):
    stop_values = [stop["value"] for stop in node["stops"]]
    values = [np.asarray(stop_values if all_deliveries else stop_values[:1])]
    alpha, beta, c = node["model"]
    for edge in node["edges"].values():
        left = enumerate_policy_values(edge["children"][0], all_deliveries)
        right = enumerate_policy_values(edge["children"][1], all_deliveries)
        expanded = root_many(left[:, None], right[None, :], edge["p"], edge["h"], alpha, beta, c)
        values.append(expanded.ravel())
    return np.concatenate(values)


def trace(solution):
    rows = []
    for node in solution["nodes"]:
        state = node["state"]
        row = {"history": state.history, "remaining_budget": state.budget,
               "selected": node["selected"], "value": node["value"],
               "decision_gap": node["decision_gap"], "delivery_gap": node["delivery_gap"],
               "available_candidates": [{"id": c.identifier, "modality": c.modality,
                                          "quality": c.quality} for c in state.candidates],
               "stopping_portfolios": [{"ids": o["ids"], "value": o["value"]} for o in node["stops"]],
               "events": {}}
        for action, edge in node["edges"].items():
            row["events"][action] = {"cost": COST[action], "h": edge["h"], "p": edge["p"],
                                    "probability_gradient": edge["dp"].tolist(),
                                    "operator": edge["operator"]}
        rows.append(row)
    return rows
