"""Immutable exact finite-model inputs; no numerical solver runs at import."""
from dataclasses import dataclass
from fractions import Fraction
import math
import re

PROFILE = "hepta.ndu.fixed-hidden-law.vector-reference.v1"
MAX_LAWS, MAX_DEPTH, MAX_NODES, MAX_ACTIONS = 4, 4, 31, 3
MAX_RECORDS, MAX_BITS, MAX_WORK = 20000, 4096, 16
ETA = 4.0


class ResourceFailure(RuntimeError):
    """An incomplete finite enumeration is not mathematical infeasibility."""


class LawViolation(ValueError):
    """An observed event has no support in the still-possible fixed laws."""


def exact(value, name, *, positive=False):
    if type(value) not in (int, Fraction):
        raise ValueError(name + " requires an explicit exact rational")
    value = Fraction(value)
    if value < 0 or (positive and value == 0):
        raise ValueError(name + " has an invalid sign")
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ResourceFailure(name + " exceeds4096-bit arithmetic admission")
    return value


def finite(value, name):
    if type(value) not in (int, float, Fraction):
        raise ValueError(name + " requires a finite real")
    try:
        value = float(value)
    except (ValueError, OverflowError) as error:
        raise ValueError(name + " is not representable") from error
    if not math.isfinite(value):
        raise ValueError(name + " is nonfinite")
    return value


def identity(value, name):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value):
        raise ValueError(name + " requires a bounded public identity")
    return value


def work(value):
    if type(value) is not int or not 1 <= value <= MAX_WORK:
        raise ValueError("Work must be an integer in1..16")
    return value


def coordinates(values, name, *, positive=False):
    if type(values) is not tuple or not 1 <= len(values) <= MAX_LAWS:
        raise ValueError(name + " must be an ordered nonempty tuple")
    result = []
    for row in values:
        if type(row) is not tuple or len(row) != 2:
            raise ValueError(name + " requires identity/value pairs")
        result.append((identity(row[0], "law"), exact(row[1], name, positive=positive)))
    if len({key for key, _ in result}) != len(result):
        raise ValueError(name + " repeats a law")
    return tuple(result)


@dataclass(frozen=True)
class Family:
    law_ids: tuple
    law_digests: tuple
    initial_weights: tuple

    def __post_init__(self):
        if (type(self.law_ids) is not tuple or not 1 <= len(self.law_ids) <= MAX_LAWS
                or len(set(self.law_ids)) != len(self.law_ids)):
            raise ValueError("One to four ordered unique laws are required")
        for key in self.law_ids:
            identity(key, "law")
        if (type(self.law_digests) is not tuple or len(self.law_digests) != len(self.law_ids)
                or any(type(x) is not str or not re.fullmatch(r"[0-9a-f]{64}", x)
                       for x in self.law_digests)):
            raise ValueError("Each complete declared law needs a fixed source digest")
        weights = coordinates(self.initial_weights, "nominal initial weights")
        if tuple(k for k, _ in weights) != self.law_ids or sum(v for _, v in weights) != 1:
            raise ValueError("Nominal initial weights must exactly match law order and sum to one")
        object.__setattr__(self, "initial_weights", weights)


@dataclass(frozen=True)
class Stop:
    action_id: str
    moments: tuple
    work: int = 1

    def __post_init__(self):
        identity(self.action_id, "action")
        object.__setattr__(self, "moments", coordinates(self.moments, "terminal moment", positive=True))
        work(self.work)


@dataclass(frozen=True)
class Continue:
    action_id: str
    children: tuple
    probabilities: tuple
    cost_factors: tuple
    features: tuple = (0.0,) * 8
    current_ndu_fee: float = 0.0
    work: int = 1

    def __post_init__(self):
        identity(self.action_id, "action")
        if type(self.children) is not tuple or len(self.children) != 2:
            raise ValueError("Exactly two ordered child slots are required")
        for child in self.children:
            if child is not None:
                identity(child, "child")
        if type(self.probabilities) is not tuple or not 1 <= len(self.probabilities) <= MAX_LAWS:
            raise ValueError("Ordered per-law probability rows required")
        rows = []
        for row in self.probabilities:
            if type(row) is not tuple or len(row) != 2 or type(row[1]) is not tuple or len(row[1]) != 2:
                raise ValueError("A probability row requires law and two exact masses")
            key = identity(row[0], "law")
            probabilities = tuple(exact(p, "event probability") for p in row[1])
            if sum(probabilities) != 1:
                raise ValueError("Each active law row must sum exactly to one")
            rows.append((key, probabilities))
        if len({k for k, _ in rows}) != len(rows):
            raise ValueError("Duplicate probability-law row")
        object.__setattr__(self, "probabilities", tuple(rows))
        if type(self.cost_factors) is not tuple or len(self.cost_factors) != 2:
            raise ValueError("Two declared external cost factors are required")
        factors = tuple(exact(x, "external cost factor", positive=True) for x in self.cost_factors)
        if any(not 1 <= x <= 4 for x in factors):
            raise ValueError("External cost factors must lie in[1,4]")
        object.__setattr__(self, "cost_factors", factors)
        if type(self.features) is not tuple or len(self.features) != 8:
            raise ValueError("Eight fixed visible preference features required")
        features = tuple(finite(x, "preference feature") for x in self.features)
        if any(abs(x) > 8 for x in features):
            raise ValueError("Visible preference features exceed the finite profile")
        object.__setattr__(self, "features", features)
        fee = finite(self.current_ndu_fee, "current deterministic NDU fee")
        if not 0 <= fee <= 0.1:
            raise ValueError("Current NDU fee must lie in[0,.1]")
        object.__setattr__(self, "current_ndu_fee", fee)
        work(self.work)


@dataclass(frozen=True)
class Node:
    node_id: str
    active_ids: tuple
    actions: tuple

    def __post_init__(self):
        identity(self.node_id, "history")
        if type(self.active_ids) is not tuple or not 1 <= len(self.active_ids) <= MAX_LAWS:
            raise ValueError("Exact ordered active law ids are required")
        if (type(self.actions) is not tuple or not 1 <= len(self.actions) <= MAX_ACTIONS
                or any(type(a) not in (Stop, Continue) for a in self.actions)
                or len({a.action_id for a in self.actions}) != len(self.actions)):
            raise ValueError("One to three common public actions with unique ids required")


@dataclass(frozen=True)
class Model:
    family: Family
    root: str
    nodes: tuple
    semantics: str = "same_request_fixed_complete_law_net_terminal_ce_eta4"
