"""Registered joint laws; no model, random draws, or evaluation content."""
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import math


@dataclass(frozen=True)
class Edge:
    probability: Fraction
    reward: float
    discount: float
    cost: Fraction
    next_budget: Fraction
    child: object
    quality: object


def profiles():
    axes = ([0.0, 1e-12, 0.125, 1.0, 2.0],
            [Fraction(0), Fraction(1, 256), Fraction(1, 4)],
            ["zero", "log2_over32"], [Fraction(0), Fraction(1, 4)],
            [Fraction(6), Fraction(8)], ["ordinary", "coupled"])
    for number, (eta, rate, clock, lower, budget, mode) in enumerate(product(*axes)):
        yield {"id": number, "eta": eta, "rate": rate, "clock": clock,
               "lower": lower, "budget": budget, "mode": mode,
               "kappa": 0.0 if clock == "zero" else math.log(2.0) / 32.0}


def policies():
    yield ("finish", None, None)
    for root in ("A", "B"):
        for left, right in product((0, 1), repeat=2):
            yield (root, left, right)


def build_tree(spec):
    rate, lower, budget = spec["rate"], spec["lower"], spec["budget"]

    def edge(b, p, c, burn, rf, df, child=None, quality=None):
        p, c, burn, rf = map(Fraction, (p, c, burn, rf))
        discount = math.exp(-spec["kappa"] * float(c))
        if spec["mode"] == "coupled":
            discount *= float(df)
        return Edge(p, -float(rate*c*rf), discount, c, b-c-burn,
                    child, None if quality is None else float(quality))

    root = {
        "finish": (
            edge(budget, Fraction(1, 4), 1, 0, Fraction(1, 2), 1, quality=Fraction(1, 2)),
            edge(budget, Fraction(3, 4), 1, 0, 1, Fraction(1, 2), quality=-lower)),
        "A": (
            edge(budget, Fraction(1, 3), 1, 0, Fraction(1, 2), 1, child="A0"),
            edge(budget, Fraction(2, 3), 2, Fraction(1, 4), 1, Fraction(1, 2), child="A1")),
        "B": (
            edge(budget, Fraction(2, 3), 2, 0, Fraction(3, 4), Fraction(1, 2), child="B0"),
            edge(budget, Fraction(1, 3), 1, Fraction(1, 2), Fraction(1, 4), 0, child="B1"))}
    payoffs = {
        "A0": ((Fraction(1, 2), Fraction(3, 4)), (1, -lower)),
        "A1": ((-lower, Fraction(1, 2)), (Fraction(3, 4), 1)),
        "B0": ((Fraction(3, 4), Fraction(1, 4)), (1, Fraction(1, 2))),
        "B1": ((Fraction(1, 2), -lower), (1, Fraction(3, 4)))}
    children = {}
    for root_name in ("A", "B"):
        for incoming in root[root_name]:
            b, name = incoming.next_budget, incoming.child
            actions = []
            for action in (0, 1):
                cost = action+1
                qualities = payoffs[name][action]
                actions.append((
                    edge(b, Fraction(1, 4), cost, 0,
                         1 if action == 0 else Fraction(1, 2), 1, quality=qualities[0]),
                    edge(b, Fraction(3, 4), cost, Fraction(1, 4) if action else 0,
                         Fraction(1, 2) if action == 0 else 1,
                         Fraction(1, 2) if action == 0 else 0, quality=qualities[1])))
            children[name] = (b, tuple(actions))
    return {"root": root, "children": children}


def fraction_pair(value):
    return [value.numerator, value.denominator]


def serial_edge(edge):
    return {"probability": fraction_pair(edge.probability),
            "reward_hex": edge.reward.hex(), "discount_hex": edge.discount.hex(),
            "cost": fraction_pair(edge.cost), "next_budget": fraction_pair(edge.next_budget),
            "child": edge.child,
            "quality_hex": None if edge.quality is None else edge.quality.hex()}


def serial_tree(spec, tree):
    return {"id": spec["id"], "eta_hex": spec["eta"].hex(),
            "rate": fraction_pair(spec["rate"]), "lower": fraction_pair(spec["lower"]),
            "budget": fraction_pair(spec["budget"]), "mode": spec["mode"],
            "clock": spec["clock"], "kappa_hex": spec["kappa"].hex(),
            "root": {name: [serial_edge(e) for e in edges]
                     for name, edges in tree["root"].items()},
            "children": {name: {"budget": fraction_pair(b),
                         "actions": [[serial_edge(e) for e in edges] for edges in acts]}
                         for name, (b, acts) in tree["children"].items()}}
