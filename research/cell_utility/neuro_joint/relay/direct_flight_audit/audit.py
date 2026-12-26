"""Stream all counterfactual policy columns and acquire only needed responses."""
import numpy as np

from ..direct_flight.run import elapsed, labels, tick
from ..direct_flight.simulator import check, digest, fingerprint, usable
from ..direct_flight_graph.wire import timed
from ..direct_flight_stream.online import invoke, refresh
from ..direct_flight_stream.state import DAYS, INITIAL, keys, observe, schedule
from .bitset import COLS, EVERY, FULL, LOCAL, SHARED, Paths, selected


def positions(code, tasks):
    return [3*code[q.origin, q.dest]+q.profile for q in tasks]


def contrast(direct_mask, offers):
    if direct_mask in (0, EVERY):
        arm = int(direct_mask == 0)
        check(set(offers) == {arm}, "no other call")
        return [0, 0], int(bool(offers[arm]))
    check(set(offers) == {0, 1}, "witness both answers")
    return labels([offers[0], offers[1]]), 0


def summarize(primary, alternatives, low, wire):
    summary = {}
    for label, opponent in (("frozen", 0), ("private", LOCAL)):
        gain = low[FULL]-low[opponent]
        byte_difference = wire[FULL]-wire[opponent]
        summary[label] = {}
        for audit in ("all", label):
            n = alternatives[audit]["calls"]
            charges = {}
            for fee in (0, 1, 10):
                net_before = 10000*gain-fee*byte_difference
                charges[str(fee)] = dict(net_10000=net_before-1000*n,
                                         call_threshold=(net_before/(10000*n) if n else None))
            summary[label]["all" if audit == "all" else "pair"] = charges
    check(primary["calls"] == 4608, "always execute serving action")
    return summary


def simulation(world, old, reverse, times):
    tool = world.fresh()
    state = old["online"]["state"]
    check(fingerprint(tool) == state, "initial world")
    code = keys(world.held)
    initialized, setup = refresh(tool, world.train, code, INITIAL, old["plan"], reverse,
                                 times.setdefault("initial", {}))
    check(setup == old["online"]["setup"], "same setup")
    paths = Paths(initialized[0])
    primary = dict(calls=0, scans=0)
    extra = {k: dict(calls=0, scans=0) for k in ("all", "coalitions", "private", "frozen")}
    days, unresolved = {}, 0
    cols = COLS+1
    success = np.zeros((64, cols), dtype=np.int64)
    feasible = np.zeros(cols, dtype=np.int64)
    sweeps = np.full(cols, setup["scans"], dtype=np.int64)
    differs = np.zeros(cols, dtype=np.int64)
    for day in DAYS:
        start = tick()
        paths.start_day()
        tasks = schedule(world.held, day)
        day_extra, day_unresolved, selected_trace, states = 0, 0, [], []
        for block in range(48):
            batch = tasks[8*block:8*(block+1)]
            slots = positions(code, batch)
            choices = paths.freeze(slots)
            inputs, active_reports = [], []
            for cell, (q, direct, slot) in enumerate(zip(batch, choices, slots, strict=True)):
                arm = selected(direct, FULL)
                frozen = selected(direct, 0)
                private = selected(direct, LOCAL)
                split = direct not in (0, EVERY)
                offers, cost = {}, [0, 0]
                for action in ((arm, 1-arm) if split else (arm,)):
                    recipients = direct if action == 0 else EVERY ^ direct
                    check(recipients != 0, "no speculative queries")
                    t = times.setdefault("serving" if action == arm else "extra", {})
                    found, cost[action] = invoke(tool, q, action, t)
                    offers[action] = timed(t, "filter", usable, q, action, found)
                    facts = timed(t, "observe", observe, code, q, action, found)
                    inputs.append((cell, recipients, facts))
                    if action == arm:
                        active_reports.append(facts)
                        primary["calls"] += 1
                        primary["scans"] += cost[action]
                        selected_trace.append([vars(q), arm, digest(offers[action]), len(found), cost[action]])
                    else:
                        day_extra += 1
                        for name, condition in (("all", True),
                                                ("coalitions", direct & SHARED not in (0, SHARED)),
                                                ("frozen", arm != frozen), ("private", arm != private)):
                            if condition:
                                extra[name]["calls"] += 1
                                extra[name]["scans"] += cost[action]
                gains, unknown = contrast(direct, offers)
                day_unresolved += unknown
                use = np.unpackbits(np.frombuffer(direct.to_bytes(33, "little"), dtype=np.uint8),
                                    bitorder="little", count=cols).astype(bool)
                success[slot//6] += np.where(use, *gains)
                feasible += np.where(use, int(bool(offers.get(0))), int(bool(offers.get(1))))
                sweeps += np.where(use, *cost)
                differs += (use if frozen else ~use)
            before = paths.table(FULL)
            timed(times, "bitsets", paths.finish_round, inputs, reverse)
            after = paths.table(FULL)
            a, b = (int.from_bytes(x, "little") for x in (before, after))
            states.append([after.hex(), (b & ~a).bit_count(), (a & ~b).bit_count(), active_reports])
        reference = old["online"]["days"][day]
        check(digest(selected_trace) == reference["selected_trace"] and digest(states) == reference["states"],
              "same selected trajectory and evidence")
        unresolved += day_unresolved
        days[day] = dict(extra=day_extra, unresolved=day_unresolved)
        times[day] = elapsed(start)
    check(fingerprint(tool) == state and primary["scans"] == old["online"]["counts"]["scans"],
          "unchanged selected path")
    check(extra["all"]["calls"] == sum(row["extra"] for row in days.values()), "extra calls")
    right = success-success[:, 0, None]
    low = success.sum(axis=0).tolist()
    wire = paths.wire()
    summary = summarize(primary, extra, low, wire)
    return dict(setup=dict(calls=setup["calls"], scans=setup["scans"]), serving=primary, extra=extra,
                days=days, unresolved=unresolved, audited=summary,
                logical_bytes=dict(shared=384*32, private=8*48, peak_suppression=paths.peak*4*32),
                columns=["lower_bound", "feasible", "scans", "wire", "changed", "groups_better", "groups_worse"],
                data=[list(row) for row in zip(low, feasible.tolist(), sweeps.tolist(), wire,
                      differs.tolist(), (right > 0).sum(axis=0).tolist(), (right < 0).sum(axis=0).tolist(),
                      strict=True)])
