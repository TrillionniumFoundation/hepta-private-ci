from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check
from ..direct_flight_arrival.rollout import SEEDS, ORDERS, reorder
from ..direct_flight_delay.route import assignment
from ..direct_flight_period.rollout import round_schedule
from ..direct_flight_stream.state import schedule, DAYS
from ..direct_flight_retry.policy import FIELDS as OLD_FIELDS
from .rollout import calendar, POLICIES, FIELDS

RESULT = ("cheap", "net", "first_delta", "wire_delta", "harm", "raw_harm", "worst_640000",
          "vs_single_ceiling", "daily")
FEES = (5, 10, 20)


def anchor(panel, prior, ix):
    for name, earlier in (("none", "none"), ("uncapped", "conditional_merge")):
        old = dict(zip(OLD_FIELDS, prior["panels"]["4"][ix][earlier], strict=True))
        current = dict(zip(FIELDS, panel[name], strict=True))
        for key in ("calls", "wire", "extra", "rounds", "rescued", "feasible", "path"):
            check(old[key] == current[key], "old "+name+" "+key)
        check(old["first_scans"]+old["extra_scans"] == current["scans"], "old scans")


def score(src, tasks, panel, paths, ceiling):
    records, baseline = {}, None
    for name in POLICIES:
        observed = dict(zip(FIELDS, panel[name], strict=True))
        groups = [0]*64
        daily = []
        for queries, day in zip(tasks, paths[name], strict=True):
            hits = second = 0
            for q, action, retry in zip(queries, day.actions, day.issued, strict=True):
                win = src.truth[q][action ^ retry]
                if retry:
                    check(src.selected(q, action).price is None, "failed primary")
                    second += win
                groups[src.roster[q.origin, q.dest]//2] += win
                hits += win
            check(second == day.rescued, "immediate hit")
            daily.append(hits*10000-1000*sum(day.issued)-day.wire)
        if name == "none":
            baseline = groups
        gains = [a-b for a, b in zip(groups, baseline, strict=True)]
        added = observed["wire"]-panel["none"][1]
        cost = observed["extra"]*1000+added
        margins = [640000*g-cost for g in gains]
        net = 10000*sum(groups)-observed["calls"]*1000-observed["wire"]
        check(net == sum(daily)-4863080, "daily prices")
        records[name] = [sum(groups), net, sum(gains)-observed["rescued"], added,
                         sum(v < 0 for v in margins), sum(v < 0 for v in gains),
                         min(margins), sum(groups)-ceiling, daily]
    return records


def perform(src, reverse, prior, times, bounds=None):
    t = tick()
    roster = [schedule(src.world.held, day) for day in DAYS]
    assignment_orders = [assignment(s)[0] for s in SEEDS]
    groups, totals, simulations = [], [], 0
    for j, mode in enumerate(ORDERS):
        tasks = [reorder(qs, mode, day) for qs, day in zip(roster, DAYS, strict=True)]
        current, outcomes = [], []
        for i, orders in enumerate(assignment_orders):
            batches = [round_schedule(qs, order, src.roster)
                       for qs, order in zip(tasks, orders, strict=True)]
            panel, paths, count = calendar(src, batches, reverse)
            if mode == -1:
                anchor(panel, prior, i)
            simulations += count
            current.append(panel)
            if bounds is not None:
                bound = bounds[j]
                check(bound["order"] == mode and not bound["truncated"], "published exact ceiling")
                outcomes.append(score(src, tasks, panel, paths, bound["upper"]))
        groups.append(current)
        totals.append(outcomes)
    times["rollout"] = elapsed(t)
    return dict(fields=list(FIELDS), orders=list(ORDERS), seeds=list(SEEDS), panels=groups,
                simulated_days=simulations), totals


def contrast(groups, scores, candidate, reference):
    differences = []
    for observed, outcomes in zip(groups, scores, strict=True):
        assignments = []
        for panel, rows in zip(observed, outcomes, strict=True):
            x, y = panel[candidate], panel[reference]
            outcome, control = rows[candidate], rows[reference]
            h, c, b, r = outcome[0]-control[0], x[2]-y[2], x[1]-y[1], x[3]-y[3]
            effect = x[6]-y[6]
            primary = outcome[2]-control[2]
            dates = [u-v for u, v in zip(outcome[-1], control[-1], strict=True)]
            values = [10000*h-100*price*c-b for price in FEES]
            check(sum(dates) == values[1] == outcome[1]-control[1] and h == effect+primary,
                  "contrast decomposition")
            assignments.append([h, c, b, r, effect, primary, x[4]-y[4]]+values+dates)
        differences.append(assignments)
    averages = [[sum(xs)/4 for xs in zip(*items, strict=True)] for items in differences]
    pooled = [sum(x) for x in zip(*(row for order in differences[1:] for row in order), strict=True)]
    order_values = [row[8] for row in averages[1:]]
    return dict(original=averages[0], totals=pooled, mean=pooled[8]/64,
                min_order=min(order_values), max_order=max(order_values), wins=sum(v > 0 for v in order_values),
                ties=order_values.count(0), min_single=min(v[8] for group in differences[1:] for v in group),
                worst_omission=(pooled[8]-max(pooled[10:]))/64)


def summarize(groups, scores):
    comparisons = {name: contrast(groups, scores, name, "none") for name in POLICIES}
    matched = {name: contrast(groups, scores, "conditional", name) for name in POLICIES}
    primary = comparisons["conditional"]
    passed = (primary["min_order"] > 0 and primary["worst_omission"] > 0
              and all(matched[k]["mean"] > 0 for k in ("direct", "all")))
    columns = ["hits", "queries", "bytes", "rounds", "direct_effect", "later_effect", "scans",
               "price_05", "price_10", "price_20"]+list(DAYS)
    return dict(columns=columns, fields=list(RESULT), rows=scores, vs_none=comparisons,
                conditional_vs=matched, passed=passed)
