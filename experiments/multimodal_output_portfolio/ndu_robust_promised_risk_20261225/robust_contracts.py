"""Exact intervals and visible-history contracts; no probability estimation."""
from dataclasses import dataclass
from fractions import Fraction as F
from frozen_reference import contracts

rational, finite = contracts.rational, contracts.finite
MAX_NODES, MAX_DEPTH = contracts.MAX_NODES, contracts.MAX_DEPTH
PROFILE = "hepta.ndu.robust-promised-moment.rectangular-binary.v1"


@dataclass(frozen=True)
class ProbabilityBand:
    nominal: F
    lower: F
    upper: F

    def __post_init__(self):
        for name in ("nominal", "lower", "upper"):
            object.__setattr__(self, name, rational(getattr(self, name), name+" probability"))
        if not 0 <= self.lower <= self.nominal <= self.upper <= 1:
            raise ValueError("Require 0 <= lower <= nominal <= upper <= 1")

    @classmethod
    def from_tv(cls, nominal, radius):
        nominal = rational(nominal, "nominal probability")
        radius = rational(radius, "binary TV radius")
        if nominal > 1 or radius > 1:
            raise ValueError("Probability and TV radius must be in [0,1]")
        return cls(nominal, max(F(0), nominal-radius), min(F(1), nominal+radius))

    @property
    def possible(self):
        return (self.lower < 1, self.upper > 0)

    @property
    def endpoints(self):
        return tuple(sorted({self.lower, self.upper}))


@dataclass(frozen=True)
class MomentInterval:
    lower: F
    upper: F

    def __post_init__(self):
        for name in ("lower", "upper"):
            object.__setattr__(self, name, rational(getattr(self, name), name+" terminal moment", positive=True))
        if self.lower > self.upper:
            raise ValueError("Terminal moment interval is reversed")


def identity_and_work(action_id, work):
    if not isinstance(action_id, str) or not action_id:
        raise ValueError("Nonempty action identity required")
    if type(work) is not int or not 1 <= work <= 16:
        raise ValueError("Declared local work must be in 1..16")


@dataclass(frozen=True)
class Stop:
    action_id: str
    moments: MomentInterval
    nominal_utility: float
    work: int = 1

    def __post_init__(self):
        identity_and_work(self.action_id, self.work)
        if type(self.moments) is not MomentInterval:
            raise ValueError("A checked positive terminal moment interval is required")
        value = finite(self.nominal_utility, "declared nominal terminal utility")
        if not 0 <= value <= 1:
            raise ValueError("Nominal terminal utility must lie in [0,1]")
        object.__setattr__(self, "nominal_utility", value)


@dataclass(frozen=True)
class Continue:
    action_id: str
    children: tuple
    probability: ProbabilityBand
    cost_factors: tuple
    features: tuple
    current_ndu_fee: float
    work: int = 1

    def __post_init__(self):
        identity_and_work(self.action_id, self.work)
        if type(self.probability) is not ProbabilityBand:
            raise ValueError("A checked binary interval is required")
        children, factors, features = tuple(self.children), tuple(self.cost_factors), tuple(self.features)
        if len(children) != 2 or len(factors) != 2:
            raise ValueError("Two ordered visible event classes are required")
        for child, possible in zip(children, self.probability.possible):
            if not possible and child is not None:
                raise ValueError("An event impossible under every admitted law must be absent")
            if possible and (not isinstance(child, str) or not child):
                raise ValueError("Every possibly positive event requires an explicit child")
        factors = tuple(rational(x, "external branch factor", positive=True) for x in factors)
        if any(not 1 <= x <= 4 for x in factors):
            raise ValueError("External factors must lie in [1,4]")
        if len(features) != 8:
            raise ValueError("Eight fixed visible preference features are required")
        features = tuple(finite(x, "visible preference feature") for x in features)
        fee = finite(self.current_ndu_fee, "current nominal NDU fee")
        if any(abs(x) > 8 for x in features) or not 0 <= fee <= .1:
            raise ValueError("Preference inputs or NDU fee exceed the frozen bounded profile")
        for name, value in (("children", children), ("cost_factors", factors),
                            ("features", features), ("current_ndu_fee", fee)):
            object.__setattr__(self, name, value)


@dataclass(frozen=True)
class Node:
    node_id: str
    actions: tuple

    def __post_init__(self):
        actions = tuple(self.actions)
        if not isinstance(self.node_id, str) or not self.node_id:
            raise ValueError("Visible-history identity required")
        if not 1 <= len(actions) <= 3 or not all(type(a) in (Stop, Continue) for a in actions):
            raise ValueError("One to three checked actions are required")
        if len({a.action_id for a in actions}) != len(actions):
            raise ValueError("Action identities must be unique within a visible history")
        object.__setattr__(self, "actions", actions)


@dataclass(frozen=True)
class Tree:
    nodes: tuple
    root: str
    law_identity: str
    nominal_extension: str
    moment_semantics: str = "same_static_target_complete_net_return"

    def __post_init__(self):
        nodes = tuple(self.nodes)
        if not 1 <= len(nodes) <= MAX_NODES or not all(type(n) is Node for n in nodes):
            raise ValueError("A bounded tuple of visible nodes is required")
        if len({n.node_id for n in nodes}) != len(nodes):
            raise ValueError("Visible node identities must be unique")
        if not isinstance(self.law_identity, str) or not self.law_identity:
            raise ValueError("An explicit law-set provenance identity is required")
        if self.nominal_extension != "declared_bookkeeping_at_nominally_impossible_histories":
            raise ValueError("The nominal continuation extension must be explicitly declared")
        if self.moment_semantics != "same_static_target_complete_net_return":
            raise ValueError("The same-static-target complete-return contract is required")
        index = {n.node_id: n for n in nodes}
        if self.root not in index:
            raise ValueError("Missing root history")
        active, visited = set(), set()

        def visit(name, depth):
            if name not in index or name in active or depth > MAX_DEPTH:
                raise ValueError("Missing, cyclic or too-deep history")
            if name in visited:
                raise ValueError("Merging visible histories is outside this finite profile")
            visited.add(name)
            active.add(name)
            for action in index[name].actions:
                if type(action) is Continue:
                    for child in action.children:
                        if child is not None:
                            visit(child, depth+1)
            active.remove(name)
        visit(self.root, 0)
        if visited != set(index):
            raise ValueError("Unreachable nodes are not accepted")
        object.__setattr__(self, "nodes", nodes)
