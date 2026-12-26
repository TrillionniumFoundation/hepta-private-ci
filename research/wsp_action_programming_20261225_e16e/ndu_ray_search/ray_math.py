from collections import defaultdict
from fractions import Fraction
import hashlib


def action_at(lines, position):
    return max(lines, key=lambda line: (line[1] + position * line[0], -line[2]))[2]


def limit_action(lines, position, right):
    orientation = 1 if right else -1
    return max(lines, key=lambda line: (line[1] + position * line[0], orientation * line[0], -line[2]))[2]


def action_events(lines):
    """Return exact-point and right-limit actions on a finite affine envelope."""
    by_slope = {}
    for line in lines:
        previous = by_slope.get(line[0])
        if previous is None or (line[1], -line[2]) > (previous[1], -previous[2]):
            by_slope[line[0]] = line
    hull, starts = [], []
    for line in sorted(by_slope.values()):
        crossing = None
        while hull:
            previous = hull[-1]
            crossing = (previous[1] - line[1]) / (line[0] - previous[0])
            if len(hull) == 1 or crossing > starts[-1]:
                break
            hull.pop()
            starts.pop()
        hull.append(line)
        starts.append(crossing)
    initial = action_at(lines, Fraction(0))
    events = []
    after_zero = limit_action(lines, Fraction(0), True)
    if after_zero != initial:
        events.append((Fraction(0), initial, after_zero))
    for crossing in starts[1:]:
        if 0 < crossing < 1:
            events.append((crossing, action_at(lines, crossing), limit_action(lines, crossing, True)))
    endpoint = action_at(lines, Fraction(1))
    if endpoint != limit_action(lines, Fraction(1), False):
        events.append((Fraction(1), endpoint, endpoint))
    return initial, events


def policy_distribution(case, actions):
    occupancy = [Fraction()] * len(actions)
    occupancy[0] = Fraction(1)
    payoff = defaultdict(Fraction)
    calls = Fraction()
    reachable = set()
    for position, (mass, selected) in enumerate(zip(occupancy, actions, strict=True)):
        if not mass:
            continue
        assert case["masks"][position][selected]
        reachable.add(position)
        calls += mass
        fee = case["fees"][position]
        if selected == 0:
            payoff[-fee] += mass
        elif selected in (4, 5):
            correct = case["posterior"][position] if selected == 5 else 1 - case["posterior"][position]
            payoff[1 - fee] += mass * correct
            payoff[-1 - fee] += mass * (1 - correct)
        else:
            for probability, child, _ in case["edges"][position][selected]:
                assert child > position
                occupancy[child] += mass * probability
    payoff = {value: mass for value, mass in payoff.items() if mass}
    assert sum(payoff.values(), Fraction()) == 1 and 1 <= calls <= 7
    return {"payoff": payoff, "calls": calls, "reachable": reachable}


def pooled(distributions):
    payoff = defaultdict(Fraction)
    for distribution in distributions:
        for value, mass in distribution["payoff"].items():
            payoff[value] += mass / len(distributions)
    calls = sum((distribution["calls"] for distribution in distributions), Fraction()) / len(distributions)
    return payoff, calls


def replace_distribution(pool, old, new, worlds):
    for value in old["payoff"].keys() | new["payoff"].keys():
        pool[value] += (new["payoff"].get(value, Fraction()) - old["payoff"].get(value, Fraction())) / worlds
        if not pool[value]:
            del pool[value]


def meets_budget(metrics, baseline):
    return (metrics["mean"] >= baseline["mean"] and metrics["pooled_CVaR95"] <= baseline["pooled_CVaR95"]
            and metrics["calls"] <= baseline["calls"] and metrics["J"] > baseline["J"])


def action_identity(actions):
    return hashlib.sha256(b"".join(bytes(value) for value in actions)).hexdigest()
