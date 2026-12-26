from fractions import Fraction

from ..direct_flight.run import elapsed, profile, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_stream.state import DAYS
from .half import ORDER, State, change, half

FIXED = tuple(dict.fromkeys([(4, k) for k in ORDER]+[(k, k) for k in ORDER]))
PAIRS = {f"k{a}_{b}": (a, b) for a, b in FIXED}
NAMES = ("fresh", "delayed", "clock")+tuple(PAIRS)
FIELDS = ("suffix", "changes", "up", "down", "exchanges", "wire", "feasible", "scans", "trace")


def choice(name, today, previous, j):
    if name == "fresh":
        return change(today)
    if name == "delayed":
        return 4 if previous is None else change(previous)
    if name == "clock":
        return (4, 8, 2)[j % 3]
    return PAIRS[name][1]


def check_rule(name, k, counts):
    d = len(counts)-1
    if name in PAIRS:
        expected = PAIRS[name][1]
    elif name == "clock":
        expected = [4, 8, 2][d % 3]
    elif name == "delayed" and not d:
        expected = 4
    else:
        h = counts[d if name == "fresh" else d-1]
        expected = min(ORDER, key=lambda x: Fraction(7*h*(x-1), 384)+Fraction(70*24, 10000*x))
    check(k == expected, "peer decision")


def observe(src, seed, reverse, clocks):
    _, batches = inputs(src, seed)
    cache, records = {}, {}

    def run(d, side, state, k):
        key = d, side, state, k
        if key not in cache:
            segment = batches[d][:24] if side == 0 else batches[d][24:]
            cache[key] = half(src, state, segment, k, reverse)
        return cache[key]

    for name in NAMES:
        opening = [src.initial]*8
        prior = [None]*8
        suffix, changes, traces = [], [], []
        up = down = exchanges = feasible = 0
        scans = src.setup["scans"]
        for d in range(len(DAYS)):
            first = PAIRS[name][0] if name in PAIRS else 4
            pre = run(d, 0, State(opening[0], opening[0]), first)
            midpoint = [pre.end.published]*8
            t = tick()
            drift = [(u ^ v).bit_count() for u, v in zip(opening, midpoint, strict=True)]
            decisions = [choice(name, h, old, d) for h, old in zip(drift, prior, strict=True)]
            clocks[name].append(elapsed(t))
            check(len(set(decisions)) == len(set(drift)) == 1, "independent peer agreement")
            changes.append(drift[0])
            k = decisions[0]
            suffix.append(k)
            check_rule(name, k, changes)
            end = run(d, 1, pre.end, k)
            for item in (pre, end):
                traces.append(item.trace)
                up += item.up
                down += item.down
                exchanges += item.exchanges
                feasible += item.feasible
                scans += item.scans
            opening = [end.end.published]*8
            prior = drift
        records[name] = [suffix, changes, up, down, exchanges, COMMON+up+down+70*exchanges,
                         feasible, scans, digest(traces)]
    return records, len(cache)


def select(src, reverse, times):
    t = tick()
    clocks = {k: [] for k in NAMES}
    panels, total = [], 0
    for seed in SEEDS:
        panel, count = observe(src, seed, reverse, clocks)
        panels.append(panel)
        total += count
    times["observe"] = elapsed(t)
    times["decision"] = {name: profile(ticks) for name, ticks in clocks.items()}
    return dict(fields=list(FIELDS), seeds=list(SEEDS), panels=panels, segments=total)
