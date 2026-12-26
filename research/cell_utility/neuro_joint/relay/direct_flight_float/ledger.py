"""Integer trace. Credits are unavailable until their actual settlement item."""
from collections import defaultdict
from dataclasses import dataclass

from ..direct_flight.simulator import check
from ..direct_flight_carry.codec import INF, prefix
from ..direct_flight_grant.grant import Session, ALL, RATES

TIMES = ("instant", "close", "next_close", "after_audit")
CAPS = (0, 1000, 2000, 10000, 20000)
STAGES = ("clear", "grant", "tool", "result", "reward", "price", "audit")
FIELDS = ("pre_peak", "pre_loss", "peak", "loss", "final", "peak_stage", "short_one",
          *(f"failed_{n}" for n in CAPS))


def envelope(rate):
    price = 7*(132*1971+12*1971+120*384*6+7+12*7)
    return price+96*(101+1000+rate)


def publication(actual, reverse):
    """Price bytes at the end of the batch from the earlier publisher protocol."""
    ranks = range(7, 0, -1) if reverse else range(1, 8)
    amounts = {}
    for t in sorted(actual):
        if t % 12 == 1:
            public = {}
        offers = [{k: v for k,v in row.items() if v < public.get(k, INF)} for row in actual[t]]
        changes = dict(offers[0])
        for i in ranks:
            for k, v in offers[i].items():
                changes[k] = min(changes.get(k, INF), v)
        cost = 0
        for i in ranks:
            cost += len(prefix(offers[i]))
            cost += len(prefix({k: v for k, v in changes.items() if v < offers[i].get(k, INF)}))
        public.update(changes)
        if cost:
            amounts[4*t-1] = cost
    return amounts


@dataclass(frozen=True)
class Activity:
    before: int
    checks: int
    after: int
    sales: int


def observations(days, outcomes, sellers=ALL, buyers=ALL, failures=()):
    state = Session("first", sellers, buyers)
    batches = defaultdict(list)
    for rights, _ in days:
        for event in rights:
            batches[event.batch].append(event)
    change = {}
    for j in sorted(batches):
        p = sum(state.charges)
        prev = sum(state.wins)
        for event in batches[j]:
            state.reserve(event)
        q = sum(state.charges)
        for event in batches[j]:
            state.settle(event, outcomes[event.number] and event.number not in failures)
        change[j] = Activity(q-p, len(batches[j]), sum(state.charges)-q, sum(state.wins)-prev)
    return change, state


def ledger(batch, prices, fee, rate, time):
    check(rate in RATES and time in TIMES and fee > 0, "ledger contract")
    lines = []
    due = defaultdict(int)

    def put(j, stage, amount):
        if amount:
            lines.append((j, stage, amount))

    for j in sorted(set(batch) | set(prices) | set(range(47, 576, 48))):
        if j in batch:
            a = batch[j]
            put(j, "grant", -a.before)
            put(j, "tool", -1000*a.checks)
            put(j, "result", -a.after)
            income = 10000*a.sales
            if time == "instant":
                put(j, "credit", income)
            else:
                day = 13 if time == "after_audit" else j//48+int(time == "next_close")
                due[day] += income
            put(j, "reward", -rate*a.sales)
        put(j, "price", -prices.get(j, 0))
        if j % 48 == 47:
            put(j, "credit", due.pop(j//48, 0))
    put(576, "audit", -fee)
    for day in sorted(due):
        put(577, "credit", due[day])
    return lines


def guard(lines, capital):
    """Never inspect the future. Return immediately at an uncovered obligation."""
    check(capital >= 0, "negative capital")
    for _, stage, amount in lines:
        if capital+amount < 0:
            return STAGES.index(stage), capital
        capital += amount
    return 0, capital


def analyze(lines, expected, rate):
    draw = peak = stage_at_peak = 0
    pre = None
    for _, stage, amount in lines:
        if stage == "audit":
            check(pre is None, "separate audit")
            pre = [peak, max(0, draw)]
        draw -= amount
        if draw > peak:
            peak, stage_at_peak = draw, STAGES.index(stage)
    check(pre is not None and -draw == expected and 0 < peak <= envelope(rate), "cash and ceiling")
    check(guard(iter(lines), peak) == (0, peak-draw), "critical reserve")
    short = guard(iter(lines), peak-1)[0]
    check(short > 0, "one unit less")
    fixed = [guard(iter(lines), c)[0] for c in CAPS]
    check(all((c < peak) == bool(k) for c, k in zip(CAPS, fixed, strict=True)), "failure boundary")
    return [*pre, peak, max(0, draw), -draw, stage_at_peak, short, *fixed]
