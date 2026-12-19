"""Finite public-history risk/entropic reference planner with exact rationals.

Inputs are a known finite acyclic model. Positive multiplicative factors
represent exp(-rho * incremental_reward). This module does not estimate a
transition law, identify semantic truth, or certify a learned risk model.
"""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product


def exact(value):
    if type(value) not in (int, Fraction):
        raise ValueError("exact integer or Fraction required")
    return Fraction(value)


@dataclass(frozen=True)
class Terminal:
    failure: Fraction
    moment: Fraction

    def __post_init__(self):
        object.__setattr__(self, "failure", exact(self.failure))
        object.__setattr__(self, "moment", exact(self.moment))


@dataclass(frozen=True)
class Branch:
    observation: str
    probability: Fraction
    child: str
    factor: Fraction = Fraction(1)

    def __post_init__(self):
        object.__setattr__(self, "probability", exact(self.probability))
        object.__setattr__(self, "factor", exact(self.factor))


@dataclass(frozen=True)
class Action:
    name: str
    branches: tuple


@dataclass(frozen=True)
class Decision:
    actions: tuple


@dataclass(frozen=True)
class Point:
    failure: Fraction
    moment: Fraction
    plan: tuple


@dataclass(frozen=True)
class Mixture:
    failure: Fraction
    moment: Fraction
    components: tuple


def pareto(points):
    """Retain deterministic plans not dominated in both failure and moment."""
    ordered = sorted(points, key=lambda p: (p.failure, p.moment, repr(p.plan)))
    result, best = [], None
    for point in ordered:
        if best is None or point.moment < best:
            result.append(point)
            best = point.moment
    return tuple(result)


def frontier(model, root, candidate_limit=200_000):
    """Enumerate pruned deterministic contingent plans of a finite DAG.

    Branch observations must be actually available to the controller. Merged
    hidden outcomes must be represented by one conditional public branch.
    A reused node has the same conditional law; each reached history may
    select its own continuation. Failure probabilities and moments are exact
    for this input model, not unknown deployment data.
    """
    if type(candidate_limit) is not int or candidate_limit <= 0:
        raise ValueError("positive candidate limit required")
    cache, active, work = {}, set(), {"candidate_points": 0, "visited_nodes": 0}

    def visit(key):
        if key in cache:
            return cache[key]
        if key in active:
            raise ValueError("cyclic model")
        active.add(key)
        node = model[key]
        work["visited_nodes"] += 1
        if work["visited_nodes"] > 256:
            raise ValueError("finite reference node limit exceeded")
        if isinstance(node, Terminal):
            if not 0 <= node.failure <= 1 or node.moment <= 0:
                raise ValueError("invalid terminal failure or moment")
            points = (Point(Fraction(node.failure), Fraction(node.moment),
                            ("terminal", key)),)
        elif isinstance(node, Decision):
            if not node.actions or len({a.name for a in node.actions}) != len(node.actions):
                raise ValueError("nonempty unique action names required")
            candidates = []
            for action in node.actions:
                branches = action.branches
                if not branches or sum(b.probability for b in branches) != 1:
                    raise ValueError("branch probabilities must sum to one")
                if len({b.observation for b in branches}) != len(branches):
                    raise ValueError("hidden outcomes cannot be separate public branches")
                if any(b.probability <= 0 or b.factor <= 0 for b in branches):
                    raise ValueError("positive branch probability and factor required")
                alternatives = [visit(b.child) for b in branches]
                for children in product(*alternatives):
                    work["candidate_points"] += 1
                    if work["candidate_points"] > candidate_limit:
                        raise ValueError("candidate work limit exceeded")
                    failure = sum(b.probability * p.failure
                                  for b, p in zip(branches, children))
                    moment = sum(b.probability * b.factor * p.moment
                                 for b, p in zip(branches, children))
                    plan = ("action", key, action.name,
                            tuple((b.observation, p.plan)
                                  for b, p in zip(branches, children)))
                    candidates.append(Point(failure, moment, plan))
            points = pareto(candidates)
        else:
            raise ValueError("unknown model node")
        active.remove(key)
        cache[key] = points
        return points

    return visit(root), work


def choose(points, failure_budget):
    """Optimize over randomized complete plans with at most two components.

    The public initial random choice of a complete contingent plan is part of
    the policy. Randomization is allowed here explicitly, not imposed on every
    action. Returns None exactly when this finite model is infeasible.
    """
    budget = exact(failure_budget)
    if not 0 <= budget <= 1:
        raise ValueError("failure budget outside [0,1]")
    choices = [Mixture(p.failure, p.moment, ((Fraction(1), p.plan),))
               for p in points if p.failure <= budget]
    for low, high in product(points, repeat=2):
        if low.failure < budget < high.failure:
            weight = (high.failure - budget) / (high.failure - low.failure)
            choices.append(Mixture(budget,
                                   weight * low.moment + (1 - weight) * high.moment,
                                   ((weight, low.plan), (1 - weight, high.plan))))
    return min(choices, key=lambda p: (p.moment, p.failure, repr(p.components))) if choices else None


def round_selected(points, selected, shares):
    """Round the selected two-plan policy toward its lower-risk component.

    This preserves the selected known-model risk budget. It is not a claim
    of optimality over every integer mixture with this denominator.
    """
    if type(shares) is not int or shares <= 0:
        raise ValueError("positive integer share count required")
    if len(selected.components) == 1:
        return selected
    if len(selected.components) != 2:
        raise ValueError("one or two selected components required")
    by_plan = {p.plan: p for p in points}
    weighted = sorted(((weight, by_plan[plan]) for weight, plan in selected.components),
                      key=lambda item: item[1].failure)
    (_, low), (high_weight, high) = weighted
    quota = shares * high_weight
    high_count = quota.numerator // quota.denominator
    q = Fraction(high_count, shares)
    components = tuple((weight, point.plan) for weight, point in ((1-q, low), (q, high))
                       if weight)
    return Mixture((1-q) * low.failure + q * high.failure,
                   (1-q) * low.moment + q * high.moment, components)
