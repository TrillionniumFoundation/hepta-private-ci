from ..direct_flight.simulator import check
from ..direct_flight_credit.replay import COMMON
from ..direct_flight_stream.state import DAYS
from .rollout import BILL, FIELDS, NAMES

RESULT = ("cheap", "net", "harm", "raw_harm", "worst_group_640000", "daily_net")
TARGETS = ("daily", "fresh")


def summarize(rosters, target, control):
    aggregate = []
    for rows in rosters:
        values = []
        for row in rows:
            candidate, baseline = row[target], row[control]
            diff = [a-b for a, b in zip(candidate[-1], baseline[-1], strict=True)]
            check(sum(diff) == candidate[1]-baseline[1], "booked margins")
            values.append(diff)
        aggregate.append(values)
    totals = [sum(map(sum, block))/4 for block in aggregate]
    orders = totals[1:]
    avg = sum(orders)/16
    dates = [sum(row[i] for group in aggregate[1:] for row in group)/64 for i in range(len(DAYS))]
    check(sum(dates) == avg, "calendar total")
    return dict(old=totals[0], mean=avg, minimum=min(orders), maximum=max(orders),
                wins=sum(v > 0 for v in orders), ties=orders.count(0), cases=orders,
                worst_single=min(sum(row) for group in aggregate[1:] for row in group),
                dates=dates, worst_omission=min(avg-v for v in dates))


def verify_anchors(outcome, observed, index, earlier, midday):
    daily = earlier["rows"][index]
    half = midday["rows"][index]
    for k, values in outcome.items():
        if k == "private":
            check(values[1] == daily["controls"]["private"], "private anchor")
            continue
        if k in ("daily", "lag"):
            matched = daily["policies"]["primary" if k == "daily" else k]
        elif k.startswith("k") and "_" not in k:
            matched = half["policies"][k+"_"+k[1:]]
        else:
            matched = half["policies"][k]
        check((values[0], observed[k][2], values[1]) == tuple(matched[:3]), "anchor "+k)


def compare(observed, paths, earlier, midday):
    rows = []
    for j, (panels, exact) in enumerate(zip(observed["panels"], paths, strict=True)):
        order = []
        for i, (panel, results) in enumerate(zip(panels, exact, strict=True)):
            row, private = {}, results["private"][0]
            for name in NAMES:
                groups, wins, charges = results[name]
                billed = dict(zip(FIELDS, panel["policies"][name], strict=True))
                total = sum(charges)
                check(sum(groups) == sum(wins) and total+COMMON == billed["wire"], "ledger")
                booked = [v*10000-cost for v, cost in zip(wins, charges, strict=True)]
                raw = [u-v for u, v in zip(groups, private, strict=True)]
                nets = [640000*d-total for d in raw]
                row[name] = [sum(groups), sum(booked)-BILL, sum(x < 0 for x in nets),
                             sum(x < 0 for x in raw), min(nets), booked]
            if j == 0:
                verify_anchors(row, panel["policies"], i, earlier, midday)
            order.append(row)
        rows.append(order)
    messages, tests = {}, {}
    for target, delay in (("daily", "lag"), ("fresh", "delayed")):
        messages[target] = {k: summarize(rows, target, k) for k in NAMES}
        anchor = messages[target]["k4"]
        tests[target] = (anchor["mean"] > 0 and anchor["wins"] >= 12
                         and anchor["worst_omission"] > 0 and messages[target][delay]["mean"] > 0
                         and messages[target]["private"]["minimum"] >= 0)
    return dict(rows=rows, fields=list(RESULT), margins=messages, passed=tests)
