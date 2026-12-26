"""The only inputs to selection are issued signals that have arrived and are live."""
from datetime import date
from fractions import Fraction

from ..direct_flight.simulator import check
from ..direct_flight_stream.state import DAYS

ORDER = (8, 1, 2, 4, 12, 16, 24, 48)
CALENDAR = tuple(date.fromisoformat(d) for d in DAYS)
RULES = {"live": (1, 30, False), "delayed": (2, 3, False),
         "missing": (1, 30, True), "stale": (2, 1, False), "previous": (1, 30, False)}
CONTROLS = {family+"_"+rule: (family, rule) for family in ("own", "verified")
            for rule in RULES if rule != "previous" or family == "verified"}
FIXED = {f"k{k}": k for k in ORDER} | {"private": 0}
NAMES = tuple(FIXED)+tuple(CONTROLS)


def age(now, then):
    return (CALENDAR[now]-CALENDAR[then]).days


def missing(day, rule):
    return RULES[rule][2] and (day+1) % 3 == 0


def available(today, rule):
    lag, ttl, _ = RULES[rule]
    indices = [i for i in range(today) if not missing(i, rule)
               and i+lag <= today and age(today, i) <= ttl]
    return indices[-1:] if rule == "previous" else indices


def summary(rule):
    lag, ttl, _ = RULES[rule]
    issued = list(range(len(DAYS)))
    dropped = sum(missing(i, rule) for i in issued)
    arrived = [i for i in issued if not missing(i, rule) and i+lag < len(DAYS)]
    used = [available(t, rule) for t in issued]
    return dict(dropped=dropped, arrived=len(arrived), still_pending=len(DAYS)-dropped-len(arrived),
                expired_on_arrival=sum(age(i+lag, i) > ttl for i in arrived),
                expired_by_end=sum(age(len(DAYS)-1, i) > ttl for i in arrived),
                cold=sum(not day for day in used), history_sizes=list(map(len, used)))


def decide(family, rule, history):
    live = available(len(history), rule)
    scores = {k: [] for k in ORDER}
    for i in live:
        updates = history[i]
        check(len(updates) == (1 if family == "own" else 8), "observation scope")
        for k, value in updates.items():
            scores[k].append(value)
    if family == "own":
        for k in ORDER:
            if not scores[k]:
                return k
        return max(ORDER, key=lambda k: Fraction(sum(scores[k]), len(scores[k])))
    return max(ORDER, key=lambda k: sum(scores[k]))


def recheck(name, decisions, signals):
    family, rule = CONTROLS[name]
    lag, ttl, drop = RULES[rule]
    check(len(decisions) == len(signals) == len(DAYS), "horizon")
    for d, chosen in enumerate(decisions):
        observed = []
        for i in range(d-lag+1):
            if drop and i in (2, 5, 8, 11):
                continue
            if (CALENDAR[d]-CALENDAR[i]).days > ttl:
                continue
            observed.append(i)
        if rule == "previous":
            observed = observed[-1:]
        check(observed == available(d, rule), "expiry")
        if family == "own":
            check(set(signals[d]) == {chosen}, "single observed action")
            counts = {k: [signals[i][k] for i in observed if k == decisions[i]] for k in ORDER}
            unseen = [k for k in ORDER if not counts[k]]
            target = unseen[0] if unseen else max(ORDER, key=lambda k: Fraction(sum(counts[k]), len(counts[k])))
        else:
            target = max(ORDER, key=lambda k: sum(signals[i][k] for i in observed))
        check(chosen == target, "decision transcript")
