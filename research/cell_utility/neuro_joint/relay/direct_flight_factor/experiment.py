from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check
from ..direct_flight_arrival.rollout import SEEDS, ORDERS, reorder
from ..direct_flight_delay.route import assignment
from ..direct_flight_period.rollout import round_schedule
from ..direct_flight_stream.state import schedule, DAYS
from ..direct_flight_shared.rollout import COLUMNS
from .rollout import MODES, calendar
from .attribution import explain, ORIGINS
FIELDS = ("hits", "net", "primary", "harm", "raw_harm", "worst_640000", "vs_single", "daily")
NAMES = ("hits", "empty_gain", "price_gain", "primary", "empty", "price", "wire", "rounds",
         "scans", "net_05", "net_10", "net_20")+DAYS


def score(src, tasks, panel, paths, limit):
    output = {}
    for rule in MODES:
        x = panel[rule]
        groups, dates = [0]*64, []
        first = 0
        for daily, day in zip(tasks, paths[rule], strict=True):
            count = 0
            for q, a, f, won in zip(daily, day.choice, day.flags, day.wins, strict=True):
                initial = src.truth[q][a]
                first += initial
                if f:
                    item = src.selected(q, a)
                    check((f == 1) == (item.price is None), "actual availability")
                    check(won == max(src.truth[q])-initial, "paired improvement")
                hit = initial+won
                groups[src.roster[q.origin, q.dest]//2] += hit
                count += hit
            dates.append(count*10000-1000*(384-day.flags.count(0))-day.wire)
        if rule == "00":
            old = groups
        delta = [a-b for a, b in zip(groups, old, strict=True)]
        anchor = panel["00"]
        cost = 1000*(x[0]+x[1]-anchor[0]-anchor[1])+x[5]-anchor[5]
        margins = [640000*v-cost for v in delta]
        net = 10000*sum(groups)-1000*(4860+x[0]+x[1])-x[5]
        check(net == sum(dates)-4863080 and sum(groups) == first+x[2]+x[3], "decomposition")
        output[rule] = [sum(groups), net, first, sum(t < 0 for t in margins), sum(t < 0 for t in delta),
                        min(margins), sum(groups)-limit, dates]
    return output


def perform(src, reverse, prior, times, bounds=None):
    t = tick()
    orders = [assignment(s)[0] for s in SEEDS]
    panels, scores, first = [], [], []
    original = [schedule(src.world.held, day) for day in DAYS]
    for j, mode in enumerate(ORDERS):
        tasks = [reorder(queries, mode, day) for queries, day in zip(original, DAYS, strict=True)]
        current, scored, causes = [], [], []
        for i, order in enumerate(orders):
            batches = [round_schedule(qs, idx, src.roster) for qs, idx in zip(tasks, order, strict=True)]
            panel, paths, history, facts = calendar(src, batches, reverse)
            old = prior["panels"][j][i]
            check(panel["00"] == old["joint"] and panel["11"] == old["joint_merge"], "same path")
            causes.append(explain(src.initial, history, facts))
            current.append(panel)
            if bounds is not None:
                bound = bounds[j]
                check(bound["order"] == mode and not bound["truncated"], "single-action reference")
                scored.append(score(src, tasks, panel, paths, bound["upper"]))
        panels.append(current)
        first.append(causes)
        scores.append(scored)
    times["rollout"] = elapsed(t)
    return dict(fields=list(COLUMNS), orders=list(ORDERS), seeds=list(SEEDS), panels=panels,
                first=first), scores


def difference(groups, scores, candidate, reference):
    entries = []
    for order, outcome in zip(groups, scores, strict=True):
        totals = []
        for panel, observed in zip(order, outcome, strict=True):
            a, b = panel[candidate], panel[reference]
            x, y = observed[candidate], observed[reference]
            h, first = x[0]-y[0], x[2]-y[2]
            c, p, e, f, scan, wire, wait = [a[k]-b[k] for k in range(7)]
            values = [10000*h-100*fee*(c+p)-wire for fee in (5, 10, 20)]
            dates = [u-v for u, v in zip(x[-1], y[-1], strict=True)]
            check(h == e+f+first and values[1] == x[1]-y[1] == sum(dates), "full accounting")
            totals.append([h, e, f, first, c, p, wire, wait, scan]+values+dates)
        entries.append(totals)
    pooled = [sum(v) for v in zip(*(z for batch in entries[1:] for z in batch), strict=True)]
    means = [sum(z[10] for z in batch)/4 for batch in entries]
    return dict(totals=pooled, original=means[0], n_orders=sum(v > 0 for v in means[1:]),
                min_order=min(means[1:]), min_single=min(z[10] for batch in entries[1:] for z in batch),
                weakest_date=(pooled[10]-max(pooled[12:]))/64,
                ties=sum(z[10] == 0 for batch in entries[1:] for z in batch))


PAIRS = (("10", "00"), ("11", "01"), ("01", "00"), ("11", "10"), ("11", "00"),
         ("11", "day"), ("day", "10"), ("day", "00"))


def summarize(groups, scores, first):
    contrasts = {a+"-"+b: difference(groups, scores, a, b) for a, b in PAIRS}
    values = {k: v["totals"] for k, v in contrasts.items()}
    decomposition = {}
    for i, key in enumerate(NAMES[:12]):
        im0, im1, pub0, pub1 = [values[k][i] for k in ("10-00", "11-01", "01-00", "11-10")]
        check(im1-im0 == pub1-pub0 and im0+im1+pub0+pub1 == 2*values["11-00"][i],
              "two-variable decomposition")
        decomposition[key] = dict(immediate_twice=im0+im1, publication_twice=pub0+pub1,
                                  interaction=pub1-pub0)
    changes = [v for row in first[1:] for v in row]
    origins = {k: sum(v["origin"] == k for v in changes) for k in ORIGINS}
    check(sum(origins.values()) == 64, "first decision")
    main = contrasts["11-day"]
    passed = main["totals"][10] > 0 and main["n_orders"] >= 12 and main["weakest_date"] > 0
    return dict(columns=list(NAMES), fields=list(FIELDS), rows=scores, contrasts=contrasts,
                decomposition=decomposition, origins=origins, passed=passed)
