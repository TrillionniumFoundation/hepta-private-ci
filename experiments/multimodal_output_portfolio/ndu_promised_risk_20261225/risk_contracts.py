"""Finite visible-history tree contracts; rational external-risk accounting."""

from dataclasses import dataclass
from fractions import Fraction
import math

PROFILE = "hepta.ndu.promised-exponential-moment.finite-visible-tree.v1"
MAX_NODES, MAX_DEPTH, MAX_RECORDS = 31, 4, 20000


def rational(value, name, *, positive=False):
    if type(value) not in (int, Fraction):
        raise ValueError(name + " requires an explicit exact rational")
    value = Fraction(value)
    if value < 0 or (positive and value == 0):
        raise ValueError(name + " has an invalid sign")
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 4096:
        raise ValueError(name + " exceeds the declared arithmetic resource bound")
    return value


def finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float, Fraction)):
        raise ValueError(name + " must be finite")
    try:
        value = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError(name + " is not representable") from exc
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    return value


@dataclass(frozen=True)
class Stop:
    action_id: str
    moment: Fraction
    utility: float
    work: int = 1

    def __post_init__(self):
        if not isinstance(self.action_id, str) or not self.action_id:
            raise ValueError("terminal action identity required")
        object.__setattr__(self, "moment", rational(self.moment, "terminal moment", positive=True))
        object.__setattr__(self, "utility", finite(self.utility, "terminal utility"))
        if not 0 <= self.utility <= 1:
            raise ValueError("terminal NDU utility must lie in [0,1]")
        if type(self.work) is not int or not 1 <= self.work <= 16:
            raise ValueError("terminal work must be in 1..16")


@dataclass(frozen=True)
class Continue:
    action_id: str
    children: tuple
    probabilities: tuple
    cost_factors: tuple
    features: tuple
    current_ndu_fee: float
    work: int = 1

    def __post_init__(self):
        if not isinstance(self.action_id, str) or not self.action_id:
            raise ValueError("continuation action identity required")
        children, probabilities = tuple(self.children), tuple(self.probabilities)
        factors, features = tuple(self.cost_factors), tuple(self.features)
        if not len(children) == len(probabilities) == len(factors) == 2:
            raise ValueError("exactly two ordered visible result classes are supported")
        probabilities = tuple(rational(p, "visible probability") for p in probabilities)
        if sum(probabilities) != 1:
            raise ValueError("visible probabilities must sum to exactly one")
        factors = tuple(rational(c, "external cost factor", positive=True) for c in factors)
        if any(not 1 <= c <= 4 for c in factors):
            raise ValueError("external nonnegative cost factors must lie in [1,4]")
        for child, probability in zip(children, probabilities):
            if probability == 0 and child is not None:
                raise ValueError("zero-probability branches must be absent")
            if probability > 0 and (not isinstance(child, str) or not child):
                raise ValueError("positive-probability branches require a child identity")
        if len(features) != 8:
            raise ValueError("eight visible preference features required")
        features = tuple(finite(v, "visible feature") for v in features)
        if any(abs(v) > 8 for v in features):
            raise ValueError("visible preference features exceed the finite profile")
        fee = finite(self.current_ndu_fee, "current NDU fee")
        if not 0 <= fee <= .1:
            raise ValueError("current NDU fee must lie in [0,.1]")
        if type(self.work) is not int or not 1 <= self.work <= 16:
            raise ValueError("continuation work must be in 1..16")
        for name, value in (("children", children), ("probabilities", probabilities),
                            ("cost_factors", factors), ("features", features),
                            ("current_ndu_fee", fee)):
            object.__setattr__(self, name, value)


@dataclass(frozen=True)
class Node:
    node_id: str
    actions: tuple

    def __post_init__(self):
        actions = tuple(self.actions)
        if not isinstance(self.node_id, str) or not self.node_id:
            raise ValueError("visible-history identity required")
        if not 1 <= len(actions) <= 3 or not all(type(a) in (Stop, Continue) for a in actions):
            raise ValueError("one to three checked actions required")
        if len({a.action_id for a in actions}) != len(actions):
            raise ValueError("action identities must be unique at a visible history")
        object.__setattr__(self, "actions", actions)


@dataclass(frozen=True)
class Tree:
    nodes: tuple
    root: str
    law_identity: str
    moment_semantics: str

    def __post_init__(self):
        nodes = tuple(self.nodes)
        if not 1 <= len(nodes) <= MAX_NODES or not all(type(n) is Node for n in nodes):
            raise ValueError("a bounded tuple of checked visible-history nodes is required")
        if len({n.node_id for n in nodes}) != len(nodes):
            raise ValueError("visible-history identities must be unique")
        index = {n.node_id: n for n in nodes}
        if self.root not in index:
            raise ValueError("root history is missing")
        if not isinstance(self.law_identity, str) or not self.law_identity:
            raise ValueError("declared conditional-law identity required")
        if self.moment_semantics != "same_static_target_complete_net_return":
            raise ValueError("only complete net-return moments of the same target are supported")
        visited, active = set(), set()

        def visit(node_id, depth):
            if depth > MAX_DEPTH or node_id in active or node_id not in index:
                raise ValueError("invalid, cyclic, missing or excessively deep visible tree")
            if node_id in visited:
                raise ValueError("history merging is outside this finite-tree profile")
            visited.add(node_id)
            active.add(node_id)
            for action in index[node_id].actions:
                if type(action) is Continue:
                    for child in action.children:
                        if child is not None:
                            visit(child, depth+1)
            active.remove(node_id)

        visit(self.root, 0)
        if visited != set(index):
            raise ValueError("unreachable nodes are not accepted")
        object.__setattr__(self, "nodes", nodes)
