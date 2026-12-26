"""Independent price delivery, audit and conditional coverage checks."""
from ..direct_flight.simulator import check
from ..direct_flight_witness.price import INF
from ..direct_flight_offer.value import delivery, ORDERS
from ..direct_flight_stop.verify import separate
from ..direct_flight_stop.bounds import certificate
from ..direct_flight_short.transfer import directories, history, reports
from ..direct_flight_float.ledger import publication
from ..direct_flight_grant.grant import visible, FEES
from .register import prices, LOCAL


def mappings(frames, days):
    right = []
    for group, _ in days:
        for e in group:
            levels = [INF]*8
            for t, batch in frames.items():
                if 12*(e.batch//48) < t <= e.batch//4:
                    for i, row in enumerate(batch):
                        levels[i] = min(levels[i], row.get(e.slot, INF))
            eligible = sum(1 << i for i, level in enumerate(levels) if level < e.price)
            public = sum(1 << i for _, i, _ in e.offers)
            check(eligible & public == public and public and not eligible >> e.buyer & 1, "published vs available")
            right.append((e, eligible, public, levels.count(min(levels))))
    return right


def subsets(frames, notices, groups, cert, costs, reverse):
    compact = {t: frames[t] for t in sorted(frames) if any(frames[t])}
    tape = [(t//12, batch) for t, batch in compact.items()]
    present = [sum(len(rows[i]) for rows in compact.values()) for i in range(8)]
    requested = [j//4 for rows in notices for j,k,_ in rows if not k & LOCAL]
    # Exclude empty barriers during per-subset cost replay. Preserve request boundaries.
    needed = {t: frames[t] for t in set(compact).union(requested)}
    hits = [0]*9
    maximum = 0
    for s in range(256):
        up, down = delivery(tape, s, reverse)
        check(costs[0,s].tolist() == costs[1,s].tolist() == [up,down], "exact price traffic")
        count = sum(n for i,n in enumerate(present) if s >> i & 1)
        check(up+down <= 42*count, "price bound")
        maximum = max(maximum,up+down)
        quote = prices(needed, s)
        for event, mask, _, _ in groups:
            eligible = quote[event.batch//4].get(event.slot, INF) < event.price
            check(eligible == bool(s & mask), "fixed buyer eligibility")
            hits[s.bit_count()] += int(eligible)
    for i, row in enumerate(cert["gross"]):
        total = sum(ORDERS//mask.bit_count() for _,mask,_,_ in groups if mask >> i & 1)
        check(row == [total,total], "available backup shares")
    return hits, maximum


def inspect(frames, notices, capped, reverse):
    actual, buyer, _, reply = separate(frames, notices)
    hidden = {i: reply(i)[0] for i in range(1,8)}
    idx = directories(history(actual))
    fee = {}
    for mode in FEES:
        _, _, amount, seen, lost = reports(mode, buyer, hidden, idx, {})
        check(seen == notices and lost == hidden, "audit reconstruction")
        rebuilt = {t: [dict(row) for row in rows] for t, rows in actual.items()}
        for i, changes in lost.items():
            if capped:
                check(len(changes) <= 1 and len(seen[i]) <= 1 and
                      amount[i-1] <= 5+7*len(seen[i])+6*len(changes), "short frame envelope")
            for t, k, v in changes:
                check(k not in rebuilt[t][i], "duplicate suppressed registration")
                rebuilt[t][i][k] = v
        check(rebuilt == frames, "all registered records")
        fee[mode] = sum(amount)
    cert, costs = certificate(actual, seen, lost)
    days = visible(actual, buyer)
    groups = mappings(frames, days)
    hits, maximum = subsets(frames, buyer, groups, cert, costs, reverse)
    up, down = costs[0,-1].tolist()
    check(sum(publication(actual,reverse).values()) == up+down, "published bytes")
    info = dict(up=up, down=down, hidden=sum(map(len, hidden.values())), fees=fee,
                public=[v for _,_,v,_ in groups], backups=[m for _,m,_,_ in groups],
                tied=sum(c > 1 for *_, c in groups), hits=hits, peak=maximum)
    return days, info
