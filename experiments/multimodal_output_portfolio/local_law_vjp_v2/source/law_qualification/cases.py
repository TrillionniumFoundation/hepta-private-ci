"""Predeclared synthetic nodes and shared-parameter trees; no solver binding."""
import math


def base_cases():
    common = {"delta": 0.5, "rho": 0.5, "lam": 0.125, "beta": 0.25,
              "additive_reward": -0.03125, "bound": 2.0}
    p4 = (0.125, 0.375, 0.25, 0.25)
    return {
        "constant_linear": {**common, "lam": 0.0, "additive_reward": -0.0625,
                            "probabilities": p4, "continuations": (-0.5,)*4},
        "asymmetric4": {**common, "probabilities": p4,
                        "continuations": (-0.125, -0.5, -1.125, -1.75)},
        "asymmetric8": {**common, "delta": 0.75, "lam": 0.25,
                        "additive_reward": -0.0625,
                        "probabilities": (0.03125, 0.0625, 0.09375, 0.125,
                                          0.15625, 0.1875, 0.21875, 0.125),
                        "continuations": (-0.0625, -0.3125, -0.4375, -0.5625,
                                          -0.6875, -0.9375, -1.1875, -1.5625)},
        "zero_atom": {**common, "probabilities": (0.0, 0.25, 0.25, 0.5),
                      "continuations": (-1.75, -0.25, -0.75, -1.25)},
        "zero_node": {**common, "additive_reward": 0.0,
                      "probabilities": (0.25,)*4, "continuations": (0.0,)*4},
    }


def shifted_coordinate(row, index, amount):
    return tuple(x+amount if i == index else x for i, x in enumerate(row))


def tangent_probability(row, index, amount):
    last = len(row)-1
    return tuple(x+amount if i == index else x-amount if i == last else x
                 for i, x in enumerate(row))


def logit_probability(row, index, amount):
    weights = tuple(p*math.exp(amount if i == index else 0.0)
                    for i, p in enumerate(row))
    mass = math.fsum(weights)
    return tuple(w/mass for w in weights)


def counter_node(q):
    return {"probabilities": (1.0-q, q), "continuations": (0.0, -1.0),
            "additive_reward": 0.0, "delta": 1.0, "rho": 1.0,
            "lam": 0.0, "beta": 0.5, "bound": 1.0}


def _dot(row, theta):
    return math.fsum(x*y for x, y in zip(row, theta))


def tree_spec(slot, role, theta, child_values=()):
    """Returns an actual node plus direct Jacobians, excluding child chains.

    Each of two public trees has two four-atom child nodes and one four-atom
    root. The same three theta coordinates affect every node and both trees.
    There is no neural encoder or control solve in this local interface test.
    """
    if slot not in (0, 1) or role not in ("left", "right", "root") or len(theta) != 3:
        raise ValueError("fixed two-tree/three-role menu required")
    sign = 1.0 if slot == 0 else -1.0
    law_rows = ((0.125, -0.0625, 0.03125), (-0.0625, 0.125, 0.03125),
                (0.03125, 0.0625, -0.125), (0.0, -0.03125, 0.0625))
    value_rows = ((0.03125, -0.015625, 0.0078125),
                  (0.015625, 0.03125, -0.015625),
                  (-0.03125, 0.0078125, 0.015625),
                  (0.0078125, -0.015625, 0.03125))
    if role == "right":
        law_rows = tuple(reversed(law_rows))
        value_rows = value_rows[1:]+value_rows[:1]
    if role == "root":
        law_rows = ((0.0625, -0.125, 0.03125), (-0.03125, 0.0625, 0.125),
                    (0.125, 0.03125, -0.0625), (-0.0625, -0.03125, 0.0625))
        value_rows = ((0.03125, 0.0, 0.0), (0.0, 0.03125, 0.0),
                      (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    law_jac = tuple(tuple(sign*x for x in row) for row in law_rows)
    y_jac = tuple(tuple(sign*x for x in row) for row in value_rows)
    base_p = ((0.125, 0.375, 0.25, 0.25) if role == "left" else
              (0.25, 0.125, 0.375, 0.25) if role == "right" else
              (0.25, 0.25, 0.125, 0.375))
    weights = tuple(pi*math.exp(_dot(row, theta)) for pi, row in zip(base_p, law_jac))
    mass = math.fsum(weights)
    probabilities = tuple(w/mass for w in weights)
    left_values = ((-0.125, -0.5, -1.125, -1.75),
                   (-0.1875, -0.625, -1.0, -1.375))
    right_values = ((-0.25, -0.75, -1.25, -1.5),
                    (-0.375, -0.5, -0.875, -1.625))
    if role == "root":
        if len(child_values) != 2:
            raise ValueError("two actual child values required")
        base_y = (-0.25-0.0625*slot, -1.0+0.0625*slot, *child_values)
    else:
        base_y = left_values[slot] if role == "left" else right_values[slot]
    y = tuple(yi+_dot(row, theta) for yi, row in zip(base_y, y_jac))
    scalar_jac = {
        "delta": (0.015625, 0.03125, -0.015625),
        "rho": (0.03125, -0.015625, 0.015625),
        "lam": (0.015625, 0.015625, 0.0078125),
        "beta": (-0.015625, 0.0078125, 0.015625),
        "additive_reward": (0.015625, -0.0078125, 0.00390625),
    }
    scalar_jac = {key: tuple(sign*x for x in row) for key, row in scalar_jac.items()}
    base = {"delta": 0.5 if role == "left" else 0.625 if role == "right" else 0.75,
            "rho": 0.5, "lam": 0.125, "beta": 0.25,
            "additive_reward": -0.03125 if role != "right" else -0.0625}
    scalars = {key: x+_dot(scalar_jac[key], theta) for key, x in base.items()}
    node = {**scalars, "bound": 2.0, "probabilities": probabilities,
            "continuations": y}
    return node, {"probability_logits": law_jac, "continuations": y_jac,
                  **scalar_jac}
