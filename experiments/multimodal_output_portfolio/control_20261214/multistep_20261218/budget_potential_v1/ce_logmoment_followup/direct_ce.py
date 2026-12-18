"""Finite-domain entropic CE backup with exact probability accumulation."""
from dataclasses import dataclass
from fractions import Fraction
import math


@dataclass(frozen=True)
class Atom:
    probability: Fraction
    reward: float
    discount: float
    cost: Fraction
    next_budget: Fraction
    next_state: object


@dataclass(frozen=True)
class Value:
    ce: float
    log_moment: float
    branch: str


def exact(value):
    if type(value) not in (int, Fraction):
        raise ValueError("Exact physical costs, budgets and probabilities required")
    result = Fraction(value)
    if max(result.numerator.bit_length(), result.denominator.bit_length()) > 128:
        raise ValueError("Bounded rational input geometry")
    return result


def scalar(value, low, high):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Finite represented scalar required")
    value = float(value)
    if not low <= value <= high:
        raise ValueError("Scalar outside the registered numerical domain")
    return value


def risk(eta):
    eta = scalar(eta, 0, 32)
    if 0 < eta < 1e-30:
        raise ValueError("Positive risk below the registered numerical domain")
    return eta


def weighted(probabilities, values):
    return float(sum((p*Fraction.from_float(float(x))
                      for p, x in zip(probabilities, values)), Fraction(0)))


def entropic(eta, law):
    eta = risk(eta)
    rows = tuple(law)
    if not 1 <= len(rows) <= 64:
        raise ValueError("One to sixty-four complete atoms required")
    parsed = [(exact(p), scalar(x, -512, 512)) for p, x in rows]
    if any(not 0 <= p <= 1 for p, _ in parsed) or sum(
            (p for p, _ in parsed), Fraction(0)) != 1:
        raise ValueError("Probabilities must be nonnegative and sum exactly to one")
    support = [(p, x) for p, x in parsed if p]
    probabilities, values = zip(*support)
    center = weighted(probabilities, values)
    if eta == 0:
        return Value(center, 0.0, "mean")
    low, high = min(values), max(values)
    if low == high:
        return Value(low, -eta*low, "constant")
    width = Fraction.from_float(high)-Fraction.from_float(low)
    if Fraction.from_float(eta)*width <= Fraction(1, 2):
        terms = [math.expm1(-eta*(x-center)) for x in values]
        offset = weighted(probabilities, terms)
        log_centered = math.log1p(offset)
        return Value(center-log_centered/eta,
                     math.fsum((-eta*center, log_centered)), "centered_expm1")
    # The smallest support value is an exponential pivot, not a mean-quality label.
    terms = [math.exp(-eta*(x-low)) for x in values]
    mass = weighted(probabilities, terms)
    log_scaled = math.log(mass)
    return Value(low-log_scaled/eta,
                 math.fsum((-eta*low, log_scaled)), "pivot_logsumexp")


def admitted_atoms(budget, atoms):
    budget = exact(budget)
    atoms = tuple(atoms)
    if not 0 <= budget <= 64 or not 1 <= len(atoms) <= 64:
        raise ValueError("Finite budget and atom count required")
    for atom in atoms:
        p, c, b = map(exact, (atom.probability, atom.cost, atom.next_budget))
        if not (0 <= p <= 1 and 0 <= c <= budget and 0 <= b <= budget-c):
            raise ValueError("Infeasible joint atom, including zero-probability atoms")
        scalar(atom.reward, -128, 128)
        scalar(atom.discount, 0, 1)
    if sum((exact(a.probability) for a in atoms), Fraction(0)) != 1:
        raise ValueError("Complete joint probability mass required")
    return atoms


def backup(eta, budget, atoms, successor_value):
    eta = risk(eta)
    atoms = admitted_atoms(budget, atoms)  # All physical atoms before any callback.
    law = []
    for atom in atoms:
        if atom.probability == 0:
            continue
        continuation = 0.0
        if atom.discount != 0:
            child_eta = eta*atom.discount
            if eta > 0 and child_eta == 0:
                raise ValueError("Positive effective risk underflow")
            risk(child_eta)
            child = scalar(successor_value(atom.next_state, atom.next_budget,
                                           child_eta), -256, 256)
            continuation = atom.discount*child
        # This rounded local X is distinct from the exact full-path oracle.
        payoff = math.fsum((float(atom.reward), continuation))
        law.append((exact(atom.probability), payoff))
    return entropic(eta, law)
