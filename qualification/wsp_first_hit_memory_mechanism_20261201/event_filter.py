"""Finite exact event filter for a declared rational CTMC, never a checkpoint loader.

The physical process continues after a hit. The historical event bit does not
clear on an endogenous physical reset or a sensor-health change.
"""
from fractions import Fraction


def exact(value):
    if type(value) is int:
        value = Fraction(value)
    if type(value) is not Fraction:
        raise ValueError("integer or Fraction required; no implicit F64 law")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 4096:
        raise OverflowError("finite rational input cap")
    return value


def generator_lift(generator, event):
    q = tuple(tuple(exact(x) for x in row) for row in generator)
    n = len(q)
    if not 1 <= n <= 64 or any(len(row) != n for row in q):
        raise ValueError("bounded square row generator")
    event = frozenset(event)
    if not event or any(type(i) is not int or not 0 <= i < n for i in event):
        raise ValueError("nonempty declared event set")
    for i, row in enumerate(q):
        if sum(row, Fraction()) != 0 or row[i] > 0 or any(x < 0 for j, x in enumerate(row) if i != j):
            raise ValueError("exact conservative generator required")
    states = tuple((0, i) for i in range(n) if i not in event) + tuple((1, i) for i in range(n))
    positions = {state: i for i, state in enumerate(states)}
    out = [[Fraction() for _ in states] for _ in states]
    for row, (hit, physical) in enumerate(states):
        for after, rate in enumerate(q[physical]):
            flag = 1 if hit or after in event else 0
            out[row][positions[flag, after]] = rate
    return dict(generator=tuple(tuple(row) for row in out), states=states,
                physical_states=n, event=event)


def mass(values, length):
    values = tuple(exact(x) for x in values)
    if len(values) != length or min(values) < 0 or sum(values, Fraction()) != 1:
        raise ValueError("complete normalized nonnegative exact mass")
    return values


def initialize(physical_mass, lifted):
    """Starting event mass counts at time zero, including at a new episode."""
    p = mass(physical_mass, lifted["physical_states"])
    return tuple(p[x] if flag == int(x in lifted["event"]) else Fraction()
                 for flag, x in lifted["states"])


def predict(current, transition, work, budget):
    current = mass(current, len(transition))
    rows = tuple(mass(row, len(current)) for row in transition)
    work["exact_joint_transition_applications"] = work.get("exact_joint_transition_applications", 0) + 1
    budget()
    result = tuple(sum((current[i] * rows[i][j] for i in range(len(current))), Fraction())
                   for j in range(len(current)))
    return mass(result, len(current))


def observe(current, physical_likelihood, lifted, work, budget):
    """Multiply both event layers by the same physical observation likelihood."""
    current = mass(current, len(lifted["states"]))
    likelihood = tuple(exact(x) for x in physical_likelihood)
    if len(likelihood) != lifted["physical_states"] or min(likelihood) < 0 or max(likelihood) > 1:
        raise ValueError("declared physical observation probabilities in [0,1]")
    work["joint_observation_updates_attempted"] = work.get("joint_observation_updates_attempted", 0) + 1
    budget()
    weighted = tuple(p * likelihood[x] for p, (_, x) in zip(current, lifted["states"]))
    normalizer = sum(weighted, Fraction())
    if normalizer <= 0:
        raise ValueError("impossible observation; no fallback or per-layer renormalization")
    posterior = mass(tuple(x / normalizer for x in weighted), len(current))
    work["joint_observation_updates_completed"] = work.get("joint_observation_updates_completed", 0) + 1
    return normalizer, posterior


def marginal(current, lifted):
    current = mass(current, len(lifted["states"]))
    return tuple(sum((p for p, (_, x) in zip(current, lifted["states"]) if x == i), Fraction())
                 for i in range(lifted["physical_states"]))


def event_probability(current, lifted):
    current = mass(current, len(lifted["states"]))
    return sum((p for p, (hit, _) in zip(current, lifted["states"]) if hit), Fraction())
