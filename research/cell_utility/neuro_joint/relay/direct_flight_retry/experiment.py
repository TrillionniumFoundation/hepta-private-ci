from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from .policy import FIELDS, PERIODS, POLICIES, PRIMARY, decide, path

RESULT = ("cheap", "net", "primary_delta", "gain", "wire_delta", "margin", "hurt", "raw_hurt",
          "worst_640000", "vs_union", "vs_raw_ceiling")


def outcome(src, queries, data, arms, retries):
    groups = [0]*64
    direct = primary = rescue = 0
    for q, a, issued in zip(queries, arms, retries, strict=True):
        initial = src.selected(q, a)
        hit = src.truth[q][a]
        primary += hit
        if issued:
            check(initial.price is None and not hit, "first failed")
            alt = src.selected(q, 1-a)
            hit = src.truth[q][1-a]
            check(hit == (alt.price is not None), "only valid choice")
            rescue += hit
            direct += not a
        groups[src.roster[q.origin, q.dest]//2] += hit
    check(rescue == data["rescued"] and direct == data["direct_retry"] and
          sum(groups) == primary+rescue, "rescue ledger")
    return groups


def measure(groups, baseline, row, old, union, ceiling):
    extra = row["extra"]
    h = sum(groups)-sum(baseline)
    wire = row["wire"]-old["wire"]
    cost = extra*1000+wire
    delta = [x-y for x, y in zip(groups, baseline, strict=True)]
    margins = [640000*v-cost for v in delta]
    net = sum(groups)*10000-1000*row["calls"]-row["wire"]
    earlier = sum(baseline)*10000-4860000-old["wire"]
    check(net-earlier == h*10000-cost, "incremental net")
    return [sum(groups), net, h-row["rescued"], h, wire, net-earlier, sum(m < 0 for m in margins),
            sum(v < 0 for v in delta), min(margins), net-union, sum(groups)-ceiling]


def prices(panels, outcomes):
    result = {}
    for policy in POLICIES:
        info = [dict(zip(FIELDS, panel[policy], strict=True)) for panel in panels[1:]]
        scores = [dict(zip(RESULT, row[policy], strict=True)) for row in outcomes[1:]]
        c = sum(r["extra"] for r in info)
        r = sum(p["rounds"] for p in info)
        h = sum(s["gain"] for s in scores)
        b = sum(s["wire_delta"] for s in scores)
        margin = sum(s["margin"] for s in scores)
        check(margin == h*10000-b-1000*c, "pooled accounting")
        result[policy] = dict(h=h, c=c, r=r, b=b,
                              price=[10000*h-b, 10000*c] if c else None,
                              delay=[margin, 10000*r] if r else None,
                              byte_rate=[10000*h-1000*c, 10000*b] if b else None,
                              margin=margin, worst=min(s["margin"] for s in scores),
                              wins=sum(s["margin"] > 0 for s in scores))
    return result


def perform(src, reverse, times, previous=None, ceiling=None, trigger=decide):
    t = tick()
    panels = {str(k): [] for k in PERIODS}
    outcomes = {str(k): [] for k in PERIODS}
    paired = previous is not None
    if paired:
        available = sum(max(v) for v in src.truth.values())
        union = available*10000-9216000
    for ix, seed in enumerate(SEEDS):
        tasks, batches = inputs(src, seed)
        queries = [q for day in tasks for q in day]
        for k in PERIODS:
            panel, scores = {}, {}
            base, baseline = None, None
            for name, (_, combined) in POLICIES.items():
                record, arms, retries = path(src, batches, k, name, reverse, trigger)
                panel[name] = record
                data = dict(zip(FIELDS, record, strict=True))
                if name == "none":
                    base = data
                    check(not data["extra"], "no retry")
                if not combined:
                    check(data["primary_path"] == base["primary_path"]
                          and data["wire"] == base["wire"] and data["first_scans"] == base["first_scans"],
                          "isolated path")
                if paired:
                    groups = outcome(src, queries, data, arms, retries)
                    if name == "none":
                        baseline = groups
                        anchor = previous[k][ix]
                        check(anchor["cheap"] == sum(groups) and anchor["wire"] == base["wire"],
                              "old recorded control")
                    scores[name] = measure(groups, baseline, data, base, union, ceiling)
                    if not combined:
                        check(scores[name][2] == 0, "isolated effect")
            panels[str(k)].append(panel)
            outcomes[str(k)].append(scores)
    times["rollout"] = elapsed(t)
    observed = dict(setup=src.setup, panels=panels, fields=list(FIELDS), seeds=list(SEEDS))
    if not paired:
        return observed, None
    rates = {k: prices(panels[k], values) for k, values in outcomes.items()}
    compare = rates["4"][PRIMARY]
    passed = compare["margin"] > max(0, rates["4"]["direct_merge"]["margin"]) and compare["worst"] >= 0
    return observed, dict(fields=list(RESULT), rows=outcomes, ceiling=ceiling, union_net=union,
                          available=available, budgets=rates, passed=passed)
