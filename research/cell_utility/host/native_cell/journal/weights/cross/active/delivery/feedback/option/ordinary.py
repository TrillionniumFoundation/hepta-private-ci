"""Analytic counterfactual. No service trace or unapproved observation is read."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
import json

from .audit import TABLE, INDICES, MENU, TARGET, split
from .planner import build
from ..policy import UNIVERSE, restrict


def error(group, x):
    a, b = split(group, x)
    return min(len(a), len(b))


def units(group, x):
    return len(group)+len(split(group, x)[1])


def vote(group, x):
    a, b = split(group, x)
    return int(len(a) < len(b))


def ordinary(xs, group, j):
    # The service at j has already been chosen when its feedback becomes available.
    parts = split(group, xs[j])
    return sum(error(group, x)-sum(error(part, x) for part in parts) for x in xs[j+1:])


def match(items, size):
    # One deterministic action per public prefix. Do not select individual identities.
    frontier = {0: (0, ())}
    for n, gain in items:
        other = {}
        for count, (value, path) in frontier.items():
            for take in (False, True):
                new = count+take*n
                if new <= size:
                    candidate = value+take*gain, path+(take,)
                    other[new] = max(other.get(new, (-1, ())), candidate)
        frontier = other
    return frontier[size]


def paid(group, xs, i, q):
    parts = split(group, q)
    gain = 0
    for j in range(i, len(xs)):
        gain += error(group, xs[j])-sum(error(h, xs[j]) for h in parts)
        if j < 3:
            gain += sum(paid(child, xs, j+1, q) for child in split(group, xs[j]) if child)
            return gain
    return gain


def threshold(xs, group, i, fee, mode):
    # Return net gain in fee denominator units and the number of approved cases by type.
    n, p, d = len(group), fee.numerator, fee.denominator
    if i < 3:
        branches = [threshold(xs, child, i+1, fee, mode)
                    for child in split(group, xs[i]) if child]
        best = tuple(map(sum, zip(*branches)))
    else:
        best = (0, 0, 0)
        if mode != "paid":
            value = max(ordinary(xs, group, j) for j in range(3, len(xs)))
            best = max(best, (value*d-n*p, 0, -n))
    if mode != "normal":
        for q in MENU:
            value = paid(group, xs, i, q)-units(group, q)
            best = max(best, (value*d-n*p, -n, 0))
    return best


def candidates(xs, plan):
    rows = []
    for pattern in product((0, 1), repeat=3):
        state = UNIVERSE
        group = INDICES
        for i, y in enumerate(pattern):
            group = split(group, xs[i])[y]
            if not group:
                break
            if plan.select("option", i, state, 0) is not None:
                raise ValueError("the original policy spent before reaching an extra ordinary slot")
            state = restrict(state, xs[i], y)
        if not group:
            continue
        chosen = None
        for j in range(3, len(xs)):
            q = plan.select("option", j, state, 0)
            if q is not None:
                chosen = (j, q)
                break
        gains = {j: ordinary(xs, group, j) for j in range(3, len(xs))}
        where = max(gains, key=gains.get)
        rows.append((group, chosen, where, gains))
    return rows


def charge(xs, group, pos, q, defer=False, freeze=False):
    # Per-world change from the same mandatory tasks. Choices share all earlier feedback.
    delta = {}
    extra = q is not None
    start = len(xs) if freeze else pos+int(not extra or defer)
    for h in group:
        row = TABLE[h]
        observed = q if extra else xs[pos]
        live = split(group, observed)[row[observed]]
        saved = sum(int(vote(group, x) != row[x])-int(vote(live, x) != row[x])
                    for x in xs[start:])
        delta[h] = saved-int(extra)*(1+row[observed])
    return delta


def epoch(xs):
    plan = build(xs, (0, 1, 2))
    rows = candidates(xs, plan)
    count = sum(len(group) for group, choice, _, _ in rows if choice is not None)
    cap, flags = match([(len(group), gains[where]) for group, _, where, gains in rows], count)
    fixed = max(range(3, len(xs)), key=lambda j: sum(row[3][j] for row in rows))
    actions = defaultdict(Counter)
    names = ("paid", "deferred", "same", "later", "committed", "frozen")
    for (group, choice, where, gains), take in zip(rows, flags, strict=True):
        if choice is not None:
            j, q = choice
            rest = max(range(j, len(xs)), key=gains.get)
            choices = (charge(xs, group, j, q), charge(xs, group, j, q, True),
                       charge(xs, group, j, None), charge(xs, group, rest, None),
                       charge(xs, group, j, q, freeze=True),
                       charge(xs, group, j, None, freeze=True))
            for name, changes in zip(names, choices, strict=True):
                actions[name].update(changes)
        if take:
            actions["matched"].update(charge(xs, group, where, None))
        actions["fixed"].update(charge(xs, group, fixed, None))
        if gains[where]:
            actions["best"].update(charge(xs, group, where, None))
    if sum(actions["matched"].values()) != cap:
        raise ValueError("matched count")
    a, _, _ = plan.values["natural"]
    b, spent, n = plan.values["option"]
    if (sum(actions["paid"].values()), -sum(actions["committed"].values()), count) != (a-b, spent, n):
        raise ValueError("unexpected teaching receipt")
    prices = {}
    for fee in map(Fraction, ("0", "1/2", "1", "2", "4")):
        outputs = {}
        for mode in ("normal", "paid", "either"):
            gain, tuition, normal = threshold(xs, INDICES, 0, fee, mode)
            outputs[mode] = dict(saved=str(Fraction(gain, fee.denominator)),
                                 tuition=-tuition, normal=-normal)
        prices[str(fee)] = outputs
    return dict(fixed_slot=fixed+1, prices=prices), actions


def analyze():
    result, paired = {}, defaultdict(Counter)
    for i, xs in enumerate((TARGET[:20], TARGET[20:]), 1):
        section, actions = epoch(xs)
        section["arms"] = {key: dict(approved=len(log), net=sum(log.values()))
                           for key, log in actions.items()}
        result[str(i)] = section
        for key, log in actions.items():
            paired[key].update(log)
    aggregate = {}
    for key, log in paired.items():
        delta = [log[h]-paired["paid"][h] for h in INDICES]
        aggregate[key] = dict(net=sum(log.values()), improved=sum(v > 0 for v in delta),
                              worse=sum(v < 0 for v in delta), same=delta.count(0),
                              low=min(delta), high=max(delta))
    return dict(epochs=result, versus_paid=aggregate)


if __name__ == "__main__":
    print(json.dumps(analyze(), sort_keys=True, separators=(",", ":")))
