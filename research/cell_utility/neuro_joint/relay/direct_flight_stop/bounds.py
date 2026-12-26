"""Public price history and optional responses only. No access to withheld events."""
from math import factorial
import numpy as np

from ..direct_flight.simulator import check
from ..direct_flight_witness.price import INF, SLOTS
from ..direct_flight_offer.value import ORDERS
from ..direct_flight_evidence.evidence import weigh, sign
from ..direct_flight_closed.formula import residual

BITS = np.array([1 << i for i in range(8)])
SETS = np.arange(256)
ACTIVE = (SETS[:, None] & BITS[None, :]) != 0
OTHER = SETS[:, None] & (255 ^ BITS[None, 1:])
WEIGHT = np.array([factorial(s.bit_count())*factorial(7-s.bit_count()) if s != 255 else 0 for s in range(256)])
LENGTH = np.array([6*n+residual(n) for n in range(SLOTS+1)])


def observations(actual, revealed):
    """Merge only already received replies and keep uncertainty for all other peers."""
    records = {t: [row.copy() for row in batch] for t, batch in actual.items()}
    for i, rows in revealed.items():
        check(1 <= i < 8, "sender")
        for t, k, value in rows:
            check(t in records and k not in records[t][i], "duplicate or unknown")
            records[t][i][k] = value
    starts, table = [], []
    reports, old_public, first = {}, {}, {}
    for t in sorted(records):
        check(1 <= t <= 144 and t % 12 and len(records[t]) == 8, "publication")
        if t % 12 == 1:
            public, lower, upper = {}, {}, {}
        else:
            check(t-1 in records, "missing prior publication")
        old_public[t] = public.copy()
        keys = sorted(set(public).union(*records[t]))
        if keys:
            starts.append(len(table))
        for k in keys:
            check(0 <= k < SLOTS, "slot")
            lo, hi = lower.get(k, [INF]*8), upper.get(k, [INF]*8)
            given, may = [INF]*8, [INF]*8
            price = public.get(k, INF)
            next_lo, next_hi = lo.copy(), hi.copy()
            for i, row in enumerate(records[t]):
                if k in row:
                    x = row[k]
                    check(0 <= x < hi[i], "decreasing visible offer")
                    if i:
                        check((k in actual[t][i]) == (x < price), "publication inconsistent")
                    given[i] = may[i] = next_lo[i] = next_hi[i] = x
                elif i and i not in revealed and price < hi[i]:
                    may[i] = price
                    next_lo[i] = min(lo[i], price)
            lower[k], upper[k] = next_lo, next_hi
            public[k] = min(price, min(given))
            first.setdefault((t//12, k), t % 12)
            table.append([lo, hi, given, may])
        reports[t] = upper.copy()
    limit = 84*sum(12-f for f in first.values())
    return reports, old_public, limit, starts, table


def hit_bounds(notices, reports, old_public, revealed):
    out = [[0, 0] for _ in range(8)]
    for buyer, rows in enumerate(notices):
        for j, slot, price in rows:
            if slot & 32768:
                continue
            t = j//4
            check(t in reports and slot in reports[t], "missing public history")
            visible = {i for i, v in enumerate(reports[t][slot]) if v < price}
            check(visible and buyer not in visible, "known remote buyer")
            peers = set(range(1, 8))-set(revealed)-visible-{buyer}
            optional = peers if old_public[t].get(slot, INF) < price else set()
            for i, (a, b) in enumerate(weigh(visible, optional)):
                out[i][0] += a
                out[i][1] += b
    return out


def subset_min(x):
    out = np.full((len(x), 256), INF, dtype=np.int64)
    for i, bit in enumerate(BITS):
        out[:, bit:2*bit] = np.minimum(out[:, :bit], x[:, i:i+1])
    return out


def wire(starts, table, limit):
    if not table:
        return [[0, 0] for _ in range(8)], np.zeros((2, 256, 2), dtype=np.int64)
    lo, hi, given, may = np.array(table, dtype=np.int64).transpose(1, 0, 2)
    lower, upper = subset_min(lo), subset_min(hi)
    guaranteed, possible = subset_min(given), subset_min(may)
    on = ACTIVE[None, :, 1:]
    firm, cheap = given[:, None, 1:], may[:, None, 1:]
    up_min = on & (firm < lower[:, :, None])
    up_max = on & (cheap < upper[:, :, None])
    need = (guaranteed < lower)[:, :, None] & (~on | (cheap > guaranteed[:, :, None]))
    without = possible[:, OTHER]
    can = (without < upper[:, :, None]) & (~on | (without < firm))

    def blocks(up, down):
        counts = np.add.reduceat(np.concatenate((up, down), axis=2), starts, axis=0, dtype=np.int32)
        return LENGTH[counts]

    a, b = blocks(up_min, need), blocks(up_max, can)
    check((a <= b).all() and (a[:, -1] == b[:, -1]).all(), "packet lower and upper")
    costs = np.stack((a, b)).sum(axis=1).reshape(2, 256, 2, 7).sum(axis=-1)
    spent = int(costs[0, -1].sum())
    check(spent <= limit, "public cost bound")
    shares = []
    for i, bit in enumerate(BITS):
        absent = SETS[~ACTIVE[:, i]]
        added = absent | bit
        old_matters = lo[:, i:i+1] < upper[:, absent]
        new_matters = may[:, i:i+1] < upper[:, absent]
        lower_change = np.logical_or.reduceat(old_matters, starts, axis=0)
        unchanged = ~np.logical_or.reduceat(old_matters | new_matters, starts, axis=0)
        low, high = a[:, added]-b[:, absent], b[:, added]-a[:, absent]
        other = np.arange(7) != i-1
        high[:, :, :7][:, :, other] = np.minimum(high[:, :, :7][:, :, other], 0)
        for diff in (low, high):
            diff[unchanged] = 0
            np.copyto(diff[:, :, :7], 0, where=(~lower_change)[:, :, None] & other)
        check((low <= high).all(), "paired marginal")
        p = max(int(low.sum(axis=(0, 2)) @ WEIGHT[absent]), ORDERS//8*(spent-7*limit))
        q = min(int(high.sum(axis=(0, 2)) @ WEIGHT[absent]), ORDERS//8*(spent+7*limit))
        check(p <= q, "nonempty wire interval")
        shares.append([p, q])
    return shares, costs


def certificate(actual, notices, revealed):
    reports, old_public, limit, starts, table = observations(actual, revealed)
    count = hit_bounds(notices, reports, old_public, revealed)
    amount, costs = wire(starts, table, limit)
    net = [[9000*a-y, 9000*b-x] for (a, b), (x, y) in zip(count, amount, strict=True)]
    return dict(gross=count, wire=amount, net=net, signs=[sign(row) for row in net]), costs
