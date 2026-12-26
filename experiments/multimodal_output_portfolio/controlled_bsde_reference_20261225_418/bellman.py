"""Monotone implicit B-family kernel and finite visible-history Bellman."""
from __future__ import annotations

from fractions import Fraction
import math
from reference_model import State, coefficients, feasible_actions, terminal, transition


def implicit(vminus: float, vplus: float, pplus: float, h: float,
             r: float, kappa: float, amplitude: float, q: float) -> dict[str, float]:
    numbers = (vminus, vplus, pplus, h, r, kappa, amplitude, q)
    if not all(math.isfinite(x) for x in numbers):
        raise ValueError("nonfinite B-family argument")
    if h <= 0 or not 0.25 <= pplus <= 0.75 or min(r, kappa, amplitude) < 0:
        raise ValueError("outside B-family coefficient/probability domain")
    if 12.0 * amplitude * amplitude * h >= 1.0:
        raise ValueError("declared monotonicity sufficient condition failed")
    pminus = 1.0 - pplus
    mean = pminus * vminus + pplus * vplus
    zh = math.sqrt(pminus * pplus / h) * (vplus - vminus)
    t = math.tanh(zh)
    rhs = mean + h * q - h * amplitude * t * t
    lo, hi = -abs(rhs) - 1.0, abs(rhs) + 1.0
    y = rhs / (1.0 + h * r)
    for _ in range(48):
        residual = (1.0 + h * r) * y + h * kappa * y ** 3 - rhs
        if abs(residual) <= 4.0e-16 * (1.0 + abs(rhs)):
            break
        if residual < 0.0:
            lo = y
        else:
            hi = y
        candidate = y - residual / (1.0 + h * r + 3.0 * h * kappa * y * y)
        y = candidate if lo < candidate < hi else (lo + hi) / 2.0
    denominator = 1.0 + h * r + 3.0 * h * kappa * y * y
    risk_slope = 2.0 * amplitude * math.sqrt(h * pminus * pplus) * t * (1.0 - t * t)
    return {"value": y, "mean": mean, "z": zh,
            "residual": (1.0 + h * r) * y + h * kappa * y ** 3 - rhs,
            "dminus": (pminus + risk_slope) / denominator,
            "dplus": (pplus - risk_slope) / denominator,
            "derivative_sum": 1.0 / denominator}


def make_tree(initial: State, h: Fraction, steps: int) -> dict:
    nodes = {}

    def visit(state: State, left: int, path: str, joint: tuple[Fraction, Fraction]) -> str:
        node = {"state": state, "steps_left": left, "terminal": terminal(state),
                "joint_target_history": joint, "actions": {}}
        nodes[path] = node
        for a in feasible_actions(state, left):
            children, metadata = [], []
            for sign, code in ((-1, "m"), (1, "p")):
                child, meta = transition(state, a, sign, h)
                key = path + f"/{a}{code}"
                child_joint = tuple(joint[i] * meta["target_mass"][i] for i in (0, 1))
                children.append(visit(child, left - 1, key, child_joint))
                metadata.append(meta)
            node["actions"][a] = {"children": children, "metadata": metadata,
                                   "coefficients": coefficients(state, a)}
        return path

    visit(initial, steps, "root", (1 - initial.beta, initial.beta))
    return {"h": h, "steps": steps, "nodes": nodes, "root": "root"}


def action_value(tree: dict, node: dict, action: int, values: dict[str, float]) -> dict:
    edge = node["actions"][action]
    minus, plus = edge["children"]
    c = edge["coefficients"]
    return implicit(values[minus], values[plus], float(edge["metadata"][1]["mass"]),
                    float(tree["h"]), c["r"], c["kappa"], c["amplitude"], c["q"])


def solve(tree: dict) -> dict:
    values, policies, details = {}, {}, {}
    keys = sorted(tree["nodes"], key=lambda k: (tree["nodes"][k]["steps_left"], k))
    for key in keys:
        node = tree["nodes"][key]
        candidates = [(node["terminal"], "E", None)]
        kernels = {}
        for a in sorted(node["actions"]):
            edge = node["actions"][a]
            kernel = action_value(tree, node, a, values)
            minus, plus = edge["children"]
            word = f"A{a}({policies[minus]},{policies[plus]})"
            candidates.append((kernel["value"], word, a))
            kernels[str(a)] = kernel
        # Emit first, then mode 0, then mode 1 for exact F64 ties.
        best = max(range(len(candidates)), key=lambda i: (candidates[i][0], -i))
        values[key], policies[key], choice = candidates[best]
        details[key] = {"value": values[key], "policy": policies[key], "choice": choice,
                        "terminal": node["terminal"], "kernels": kernels}
    return {"values": values, "policies": policies, "details": details}
