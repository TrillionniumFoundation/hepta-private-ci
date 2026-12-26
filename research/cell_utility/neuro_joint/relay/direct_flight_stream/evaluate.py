"""Separate paired execution opened after the selected trajectory is frozen."""
import numpy as np

from ..direct_flight.run import elapsed, labels, tick
from ..direct_flight.simulator import check, digest, fingerprint, independent, usable
from ..direct_flight_graph.wire import timed
from .online import invoke, refresh
from .state import DAYS, choose, keys, schedule


NAMES = ("online", "frozen", "lag", "same", "direct", "transfer", "union")


def costs(records, wire=0):
    return dict(setup_calls=sum(r["calls"] for r in records),
                setup_scans=sum(r["scans"] for r in records),
                wire=wire+sum(r["wire"]["total"] for r in records),
                calls=0, scans=0, cheap=0, feasible=0)


def opening(info, j, prior, current):
    first = [info["setup"]] if j == 0 else []
    return dict(online=costs(first, info["days"][DAYS[j]]["wire"]["total"]),
                frozen=costs(first), lag=costs([prior]), same=costs([current]),
                direct=costs([]), transfer=costs([]), union=costs([]))


def account(tab, choices, wins, feasible, costs, groups, group):
    for name in NAMES:
        arms = (0, 1) if name == "union" else (choices[name],)
        score = max(wins[i] for i in arms)
        tab[name]["calls"] += len(arms)
        tab[name]["scans"] += sum(costs[i] for i in arms)
        tab[name]["cheap"] += score
        tab[name]["feasible"] += max(feasible[i] for i in arms)
        groups[name][group] += score


def finalize(tab):
    for row in tab.values():
        row["all_calls"] = row["calls"]+row["setup_calls"]
        row["all_scans"] = row["scans"]+row["setup_scans"]
        row["net_tenths"] = 10*row["cheap"]-row["all_calls"]


def execute(world, prior, frozen, stream, plan, reverse, clocks):
    initial = tick()
    tools = [world.fresh() for _ in range(3)]
    check(all(fingerprint(v) == prior["state"] for v in tools), "independent initial states")
    code = keys(world.held)
    previous, lag = prior["setup"], frozen
    groups = {k: [0]*64 for k in NAMES}
    days, daily_sources = {}, {}
    full_trace = []
    for j, day in enumerate(DAYS):
        ctx = clocks.setdefault(day, {})
        rx, current = refresh(tools[2], world.train, code, day, plan, reverse,
                              ctx.setdefault("refresh", {}))
        daily_sources[day] = current
        tab = days[day] = opening(prior, j, previous, current)
        tasks = schedule(world.held, day)
        for i, (q, item) in enumerate(zip(tasks, stream[day], strict=True)):
            check(item[0] == vars(q), "fixed observation")
            options = dict(online=item[1], frozen=choose(frozen, code, q), lag=choose(lag, code, q),
                           same=choose(rx[i % 8], code, q), direct=0, transfer=1)
            data, raw, scans = [None, None], [0, 0], [0, 0]
            for arm in ((0, 1) if (i+reverse) % 2 == 0 else (1, 0)):
                found, scans[arm] = invoke(tools[arm], q, arm, ctx)
                raw[arm] = len(found)
                data[arm] = timed(ctx, "filter", usable, q, arm, found)
            check(data == timed(ctx, "independent", independent, world.records, q), "paired inventory join")
            selected = options["online"]
            check(item[2:] == [digest(data[selected]), raw[selected], scans[selected]], "selected replay")
            full_trace.append([vars(q), options, digest(data), scans, raw])
            wins = labels(data)
            feasible = list(map(bool, data))
            group = code[q.origin, q.dest]//2
            account(tab, options, wins, feasible, scans, groups, group)
        finalize(tab)
        check(tab["online"]["scans"] == prior["days"][day]["scans"], "selected scans")
        previous, lag = current, rx[0]
    check(all(fingerprint(v) == prior["state"] for v in tools) and digest(world.records) == world.original,
          "final state")
    total = {k: {f: sum(row[k][f] for row in days.values()) for f in days[DAYS[0]][k]} for k in NAMES}
    check(total["online"]["wire"] == prior["setup"]["wire"]["total"]+prior["wire"]["total"] and
          total["same"]["all_calls"]-total["online"]["all_calls"] == 2772, "policy charges")
    clocks["total"] = elapsed(initial)
    return dict(days=days, total=total, sources=daily_sources, trace=digest(full_trace)), groups


def distribution(x, served):
    return dict(worst=float(np.min(x)), worst_served=float(np.min(x[served])) if served.any() else None,
                worst_count=int((x == np.min(x)).sum()), p10=float(np.quantile(x, .1)),
                better=int((x > 0).sum()), worse=int((x < 0).sum()), equal=int((x == 0).sum()),
                average=float(np.mean(x)), best=float(np.max(x)))


def compare(total, groups):
    raw = {k: np.array(v, dtype=np.float64) for k, v in groups.items()}
    served = raw["union"] > 0
    check(all(len(v) == 64 and v.sum() == total[k]["cheap"] for k, v in raw.items()),
          "group totals")
    boot = np.random.default_rng(1906401).integers(64, size=(20_000, 64))
    net = {k: v-total[k]["all_calls"]/640 for k, v in raw.items()}
    out = dict(unserviceable=int((~served).sum()), group_requests=72,
               worst={k: dict(cheap=distribution(raw[k], served), net=distribution(net[k], served))
                      for k in NAMES}, versus={})
    for k in NAMES[1:]:
        # Subtract the integer call difference first to avoid cancellation on equal fees.
        delta = raw["online"]-raw[k]
        gain = delta-(total["online"]["all_calls"]-total[k]["all_calls"])/640
        raw_bounds = np.quantile(delta[boot].mean(axis=1)/72, [.025, .975])
        bounds = np.quantile(gain[boot].mean(axis=1)/72, [.025, .975])
        out["versus"][k] = dict(cheap=distribution(delta, served), net=distribution(gain, served),
                                raw_interval=raw_bounds.tolist(), net_interval=bounds.tolist())
    out["break_even_fee"] = (total["same"]["cheap"]-total["online"]["cheap"])/2772
    out["passed"] = all(out["versus"][k]["net_interval"][0] > 0
                        for k in ("transfer", "frozen", "same")) and out["versus"]["transfer"]["net"]["worse"] == 0
    return out
