"""Conditional robust reserves. No forecasts or adaptive workload changes."""
from collections import defaultdict
from itertools import product
from math import prod
from ..direct_flight.simulator import check
from ..direct_flight_grant.grant import Session, ALL, NONE
from ..direct_flight_float.ledger import Activity, ledger, guard, envelope, TIMES

LIMIT = 100000
PENDING = ((0,0), (8,0), (16,8), (96,96))
MAX_STATES = (1,9,81,97)


def capacity(rate, mode):
    m,n = PENDING[TIMES.index(mode)]
    bound = 96*1101+max(3642408+m*rate, 3922765+n*rate)
    check(bound <= envelope(rate), "public reserve")
    return bound


def alternatives(event):
    """0 buyer declines, 1 no seller, then failed/successful choices in invitation order."""
    buyer = int(event.buyer != 0)
    remotes = sum(int(i != 0) for _,i,_ in event.offers)
    out = [Activity(0, 1, 0, 0), Activity(13*(buyer+remotes),1,0,0)]
    for _,s,_ in sorted(event.offers):
        buyer += int(s != 0)
        after = 5*(int(event.buyer != 0)+int(s != 0))
        out.extend(Activity(13*buyer,1,after,g) for g in (0,1))
    return out


def physical(event, code):
    """Independent construction using the actual serialized grant negotiation."""
    sellers = 0 if code < 2 else 1 << sorted(event.offers)[(code-2)//2][1]
    buyers = 0 if not code else ALL
    state = Session("first", sellers, buyers)
    seller = state.reserve(event)
    check((seller == NONE) == (code < 2), "consent")
    state.settle(event, bool(code % 2))
    return Activity(sum(state.charges[:2]),1,sum(state.charges[2:]),sum(state.wins))


def shape(events):
    check(len(events) <= 96 and [e.batch for e in events] == sorted(e.batch for e in events), "order")
    check(len({(e.batch//48,e.buyer) for e in events}) == len(events), "buyer cap")
    check(len({(e.batch//48,e.slot) for e in events}) == len(events), "duplicate sale")
    counts = [2+2*len(e.offers) for e in events]
    for e,n in zip(events, counts, strict=True):
        check(alternatives(e) == [physical(e, k) for k in range(n)], "independent prices")
    return counts


def keep(states, key, debt, path):
    if key not in states or states[key][0] < debt:
        states[key] = debt, path


def corners(events):
    """Per-batch knapsack indexed by the number of successful grants."""
    out = {}
    for e in events:
        old = out.get(e.batch, {0: (0, ())})
        choices = {}
        for g,(cost, codes) in old.items():
            for code,a in enumerate(alternatives(e)):
                keep(choices, g+a.sales, cost+a.before+1000+a.after, codes+(code,))
        out[e.batch] = choices
    return out


def solve(events, prices, fee, rate, mode):
    by_batch = corners(events)
    states = {(0,0): (0, ())}
    maximum, witness = 0, ()
    size = steps = 1
    for j in sorted(set(by_batch) | set(prices) | set(range(47,576,48))):
        updated = {}
        for (carry, today), (d, prefix) in states.items():
            for g,(increment, codes) in by_batch.get(j, {0:(0,())}).items():
                steps += 1
                path = prefix+codes
                debt = d+increment
                if debt > maximum:
                    maximum, witness = debt, path
                pending = (carry, today+g)
                debt += rate*g
                if mode == "instant":
                    debt -= 10000*g
                    pending = (0,0)
                debt += prices.get(j, 0)
                if debt > maximum:
                    maximum, witness = debt, path
                if j % 48 == 47:
                    if mode == "close":
                        debt -= 10000*pending[1]
                        pending = (0,0)
                    elif mode == "next_close":
                        debt -= 10000*carry
                        pending = (pending[1],0)
                keep(updated, pending, debt, path)
        states = updated
        size = max(size, len(states))
    before = maximum
    loss = 0
    for key,(debt,path) in states.items():
        debt += fee
        if debt > maximum:
            maximum, witness = debt, path
        loss = max(loss, debt-10000*sum(key))
    check(0 < maximum <= capacity(rate, mode) and size <= MAX_STATES[TIMES.index(mode)], "capacity")
    return dict(peak=maximum, before=before, loss=loss, trace=list(witness)+(len(events)-len(witness))*[0],
                states=size, transitions=steps)


def realize(events, codes):
    sums = defaultdict(lambda: [0,0,0,0])
    for e, k in zip(events, codes, strict=True):
        a = physical(e,k)
        row = sums[e.batch]
        row[0] += a.before
        row[1] += 1
        row[2] += a.after
        row[3] += a.sales
    return {j: Activity(*values) for j, values in sums.items()}


def inspect(lines):
    peak = debt = 0
    location = None
    for j, stage, value in lines:
        debt -= value
        if debt > peak:
            peak, location = debt, [j, stage]
    return peak, max(0, debt), location


def test_witness(events, prices, fee, rate, mode, result):
    activities = realize(events, result["trace"])
    lines = ledger(activities, prices, fee, rate, mode)
    p,l,at = inspect(lines)
    check(p == result["peak"] and l <= result["loss"], "peak witness")
    check(guard(iter(lines), p)[0] == 0 and guard(iter(lines), p-1)[0] != 0, "critical amount")
    result["at"] = at


def enumerate_paths(events, counts):
    if prod(counts) > LIMIT:
        return None
    return [realize(events, path) for path in product(*(range(n) for n in counts))]


def crosscheck(paths, prices, fee, rate, mode, result):
    if paths is not None:
        peak = loss = before = 0
        for batch in paths:
            lines = ledger(batch, prices, fee, rate, mode)
            p,l,_ = inspect(lines)
            peak, loss = max(peak,p), max(loss,l)
            b,_,_ = inspect([row for row in lines if row[0] < 576])
            before = max(before,b)
        check([peak, before, loss] == [result[k] for k in ("peak","before","loss")], "all response paths")
