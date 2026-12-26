"""Strictly local history and a hard one-per-endpoint per-day counter."""
from dataclasses import dataclass
from fractions import Fraction

from ..direct_flight.simulator import check, digest

PRICES = (5, 10, 20)
PRIORS = {"uniform": (2, 2), "jeffreys": (1, 1), "cold": (2, 18), "optimistic": (4, 16),
          "profile": (2, 2)}
RULES = ("never", "first")+tuple(PRIORS)+("all",)
FIELDS = ("queries", "gains", "extra_rounds", "rounds", "scans", "cold_starts",
          "no_history", "repeat_cell_days", "cell_counts", "cell_gains", "net_cents", "trace")


@dataclass(frozen=True, slots=True)
class Event:
    batch: int
    cell: int
    q: object
    primary: int
    delayed: bool

    @property
    def allowance(self):
        return self.cell, self.batch//48


def choose(rule, price, wins, calls):
    if rule in ("never", "first", "all"):
        return rule != "never"
    a, b = PRIORS[rule]
    return 100*(a+2*wins) > price*(a+b+2*calls)


def replay(rule, price, events, observations):
    history = [[] for _ in range(8)]
    seen = set()
    for event, found in zip(events, observations, strict=True):
        values = [win for slot, win in history[event.cell] if rule != "profile" or slot == event.q.profile]
        allowed = rule == "all" or event.allowance not in seen
        if rule in PRIORS:
            a, b = PRIORS[rule]
            expected = (Fraction(a, 2)+sum(values))/(Fraction(a+b, 2)+len(values)) > Fraction(price, 100)
        else:
            expected = rule != "never"
        check((allowed and expected) == (found is not None), "purchase transcript")
        if found is not None:
            history[event.cell].append((event.q.profile, int(found)))
            seen.add(event.allowance)


def buy(source, events, price, rule):
    counts, gains = [0]*8, [0]*8
    rounds, delays, spent = set(), set(), set()
    buckets, paid = {}, []
    cold = scans = 0
    for event in events:
        cell = event.cell
        key = (cell, event.q.profile if rule == "profile" else -1)
        wins, n = buckets.get(key, (0, 0))
        if (rule != "all" and event.allowance in spent) or not choose(rule, price, wins, n):
            paid.append(None)
            continue
        check(event.primary is not None, "valid transfer")
        result = source.selected(event.q, 0)
        won = result.price is not None and result.price < event.primary
        paid.append(won)
        buckets[key] = wins+int(won), n+1
        counts[cell] += 1
        gains[cell] += won
        cold += n == 0
        spent.add(event.allowance)
        rounds.add(event.batch)
        if not event.delayed:
            delays.add(event.batch)
        scans += result.scans
    replay(rule, price, events, paid)
    c, h = sum(counts), sum(gains)
    check(rule == "all" or c == len(spent) <= 96, "cell-day budget")
    return [c, h, len(delays), len(rounds), scans, cold, counts.count(0), c-len(spent),
            counts, gains, 100*h-price*c, digest(paid)], paid
