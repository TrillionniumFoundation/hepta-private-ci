"""Conditional marginal contributions of price senders, with re-bidding."""
from collections import Counter
from dataclasses import dataclass
from itertools import permutations
from math import factorial

from ..direct_flight.simulator import check
from ..direct_flight_carry.codec import INF, prefix

N = 8
ALL = 255
ORDERS = factorial(N)
NAMES = ("extra", "up", "down", "scans", "waits", "net")
DROPS = ("lost", "same_price", "higher_useful", "unchanged", "new_choice", "reselected",
         "frozen_lost", "actual_minimum", "available_backup")
COLUMNS = ("hits_x40320", "bytes_x40320", "net_x40320", "last_hits", "last_net", "negative_margins",
           "zero_margins", "min_net", "max_net", "cheaper_with_sender")


@dataclass(frozen=True)
class Candidate:
    block: int
    batch: int
    local: bool
    offers: tuple
    submitted: tuple

    def eligible(self, subset, frozen=False):
        return self.local or self.minimum(subset, frozen) < INF

    def minimum(self, subset, frozen=False):
        values = self.submitted if frozen else self.offers
        return min((v for i, v in enumerate(values) if subset & (1 << i)), default=INF)

    def senders(self):
        return sum(1 << i for i, x in enumerate(self.offers) if x < INF)


def choose(events, subset, frozen=False):
    """The first eligible query wins the right, independently in each buyer-date."""
    selected = {}
    for i, event in enumerate(events):
        if event.block not in selected and event.eligible(subset, frozen):
            selected[event.block] = i
    return selected


def coverage(events):
    groups, local = {}, set()
    for item in events:
        groups[item.block] = groups.get(item.block, 0) | item.senders()
        if item.local:
            local.add(item.block)
    return [g for b, g in groups.items() if b not in local and g]


def delivery(tape, subset, reverse=False):
    """Replay every local decrease. Reassess suppressed bids at each boundary."""
    order = range(7, 0, -1) if reverse else range(1, 8)
    up = down = 0
    previous_day = None
    for date, updates in tape:
        if date != previous_day:
            public = {}
            previous_day = date
        bids = [{k: v for k, v in row.items() if v < public.get(k, INF)} if subset >> i & 1 else {}
                for i, row in enumerate(updates)]
        improved = dict(bids[0])
        for i in order:
            up += len(prefix(bids[i]))
            for slot, value in bids[i].items():
                improved[slot] = min(improved.get(slot, INF), value)
        for i in order:
            new = {k: v for k, v in improved.items() if v < bids[i].get(k, INF)}
            down += len(prefix(new))
        public.update(improved)
    return up, down


def drop(events, i):
    """Mute only i. Frozen forbids substitutes that did not previously bid."""
    active = ALL ^ (1 << i)
    full = choose(events, ALL)
    exact = choose(events, active)
    frozen = choose(events, active, True)
    counts = Counter()
    check(set(exact) <= set(full) and set(frozen) <= set(exact), "eligibility sets")
    for block, j in full.items():
        event = events[j]
        counts["frozen_lost"] += block not in frozen
        if not event.local:
            counts["actual_minimum"] += event.submitted[i] == event.minimum(ALL)
            counts["available_backup"] += (event.offers[i] != INF and
                                            event.submitted[i] != event.minimum(ALL))
        if block not in exact:
            counts["lost"] += 1
        elif exact[block] != j:
            counts["reselected"] += 1
        elif not event.local and event.submitted[i] == event.minimum(ALL):
            alternate = event.minimum(active)
            check(event.minimum(ALL) <= alternate < INF, "replacement")
            counts["same_price" if alternate == event.minimum(ALL) else "higher_useful"] += 1
        else:
            counts["unchanged"] += 1
    counts["new_choice"] = len(set(exact.values())-set(full.values()))
    return [counts[k] for k in DROPS]


def payoff(events, waiting, scans, tape, subset, reverse):
    chosen = choose(events, subset)
    full = choose(events, ALL)
    check(set(chosen.values()) <= set(full.values()), "would require a new search")
    base = choose(events, 0)
    extra = len(chosen)-len(base)
    check(extra == sum(bool(m & subset) for m in coverage(events)), "coverage formula")
    up, down = delivery(tape, subset, reverse)

    def resources(buyers):
        return sum(scans[j] for j in buyers.values()), len({events[j].batch for j in buyers.values()}-waiting)

    a, b = resources(chosen)
    c, d = resources(base)
    return [extra, up, down, a-c, b-d, 9000*extra-up-down]


def allocation(values, groups):
    check(len(values) == 256 and values[0] == [0]*len(NAMES), "no offer baseline")
    payments = []
    for i in range(N):
        flag = 1 << i
        gross = wire = 0
        margins = []
        decreases = 0
        for t in range(ALL+1):
            if t & flag:
                continue
            row, after = values[t], values[t | flag]
            n = t.bit_count()
            w = factorial(n)*factorial(N-n-1)
            cost = after[1]+after[2]-row[1]-row[2]
            gross += (after[0]-row[0])*w
            wire += cost*w
            margins.append(after[-1]-row[-1])
            decreases += cost < 0
        last = values[ALL ^ flag]
        check(gross == sum(ORDERS//g.bit_count() for g in groups if g & flag), "equal backup split")
        payments.append([gross, wire, 9000*gross-wire, values[-1][0]-last[0], values[-1][-1]-last[-1],
                         sum(v < 0 for v in margins), margins.count(0), min(margins), max(margins), decreases])
    for k, target in enumerate((values[-1][0], values[-1][1]+values[-1][2], values[-1][-1])):
        check(sum(v[k] for v in payments) == ORDERS*target, "complete allocation")
    return payments


def enumerate_orders(values):
    out = [[0, 0, 0] for _ in range(8)]
    for p in permutations(range(N)):
        s = 0
        for i in p:
            current = values[s]
            s |= 1 << i
            following = values[s]
            out[i][0] += following[0]-current[0]
            out[i][1] += following[1]+following[2]-current[1]-current[2]
            out[i][2] += following[-1]-current[-1]
    return out


def trial(events, tape, waiting, scans, reverse):
    groups = coverage(events)
    values = [payoff(events, waiting, scans, tape, j, reverse) for j in range(ALL+1)]
    phi = allocation(values, groups)
    best = max(range(ALL+1), key=lambda j: (values[j][-1], -j.bit_count(), -j))
    dropped = [drop(events, i) for i in range(N)]
    check(all(d[0] == p[3] for d, p in zip(dropped, phi, strict=True)), "exact muting")
    return dict(values=values, shares=phi, best=best, drop=dropped,
                coverage=[sum(g.bit_count() == i for g in groups) for i in range(1, N+1)])
