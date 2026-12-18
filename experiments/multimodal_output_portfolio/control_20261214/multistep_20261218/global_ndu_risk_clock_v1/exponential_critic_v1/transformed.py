"""Stable transformed global CE on the frozen finite known-law profile."""
import math
from fractions import Fraction

from clock import FiniteClock


def risk(eta):
    if not isinstance(eta, (int, float)) or not math.isfinite(eta) or not 0 <= eta <= 2:
        raise ValueError("The registered finite risk interval is [0,2]")
    return float(eta)


def g(eta, reward):
    eta = risk(eta)
    if not math.isfinite(reward) or not -1 <= reward <= 2.5:
        raise ValueError("Registered one-step reward support is [-1,2.5]")
    return reward if eta == 0 else -math.expm1(-eta * reward) / eta


def ce_from_u(value, eta):
    eta = risk(eta)
    if not math.isfinite(value):
        raise ValueError("Finite transformed value required")
    if eta == 0:
        return value
    scaled = eta * value
    if not scaled < 1:
        raise ValueError("A positive exponential moment is required")
    return -math.log1p(-scaled) / eta


def project_terminal(value, eta):
    """Known-support projection with an exact positive-moment margin."""
    eta = risk(eta)
    if not math.isfinite(value):
        raise ValueError("Do not repair nonfinite critic predictions")
    upper = Fraction(5, 2)
    if eta > 0:
        upper = min(upper, Fraction(255, 256) / Fraction.from_float(eta))
    high = float(upper)
    if Fraction.from_float(high) > upper:
        high = math.nextafter(high, -math.inf)
    projected = min(high, max(-4.0, value))
    return projected, {"lower": -4.0, "upper": high, "clipped": projected != value}


class ExponentialClock(FiniteClock):
    """Reuse frozen completion masks; keep reward/discount/cost/successor joint."""

    def __init__(self, graph):
        super().__init__(graph)
        for actions in graph.values():
            for action in actions:
                if (any(atom.probability not in (.5, 1.) for atom in action.atoms)
                        or math.fsum(atom.probability for atom in action.atoms) != 1):
                    raise ValueError("This finite profile requires exact half/unit probability mass")
                for atom in action.atoms:
                    g(0., atom.reward)

    def value_u(self, node, budget, eta, policy=None):
        eta = risk(eta)
        if not self.feasible(node, budget):
            raise ValueError("No pathwise feasible completion")
        if node is None:
            return 0., None
        actions = self.actions(node, budget)
        if policy is not None:
            actions = tuple(action for action in actions if action.name == policy[node])
            if not actions:
                raise ValueError("A fixed policy selected an infeasible action")
        candidates = []
        for action in actions:
            terms = []
            for atom in action.atoms:
                # Also validate and complete D=0 branches; no budget bypass.
                child = self.value_u(atom.successor, budget - atom.cost,
                                     eta * atom.discount, policy)[0]
                weight = atom.discount * math.exp(-eta * atom.reward)
                terms.append(atom.probability * (g(eta, atom.reward) + weight * child))
            candidates.append((math.fsum(terms), action.name))
        return max(candidates, key=lambda item: item[0])
