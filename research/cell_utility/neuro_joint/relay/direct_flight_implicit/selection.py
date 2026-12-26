from ..direct_flight.run import elapsed, profile, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON
from ..direct_flight_delay.route import SEEDS, assignment
from ..direct_flight_period.rollout import deploy, round_schedule
from ..direct_flight_stream.state import DAYS, schedule
from .rule import NAMES, decide, verify


def inputs(src, seed):
    tasks = [schedule(src.world.held, day) for day in DAYS]
    orders, _ = assignment(seed)
    batches = [round_schedule(qs, order, src.roster) for qs, order in zip(tasks, orders, strict=True)]
    return tasks, batches


def path(src, daily, name, cache, reverse, clocks):
    tables = [(src.initial,)*8]
    history = [[] for _ in range(8)]
    wire, scans, feasible = COMMON, src.setup["scans"], 0
    periods, trajectory = [], []
    for d, day in enumerate(DAYS):
        t = tick()
        ks = [decide(name, day, history[i]) for i in range(8)]
        clocks["choice"].append(elapsed(t))
        k = ks[0]
        check(len(set(ks)) == 1, "same period")
        verify(name, day, [x[0] for x in tables], k)
        key = d, tables[-1], k
        if key not in cache:
            cache[key] = deploy(src, tables[-1], daily[d], k, reverse)
        run = cache[key]
        wire += run.wire
        scans += run.scans
        feasible += run.count
        periods.append(k)
        trajectory.append(run.trace)
        check(len(set(run.end)) == 1, "complete publication")
        t = tick()
        for i in range(8):
            history[i].append((tables[-1][i] ^ run.end[i]).bit_count())
        clocks["change"].append(elapsed(t))
        tables.append(run.end)
    check(all(h == history[0] for h in history), "same changes")
    return dict(periods=periods, changes=history[0], wire=wire, scans=scans,
                feasible=feasible, trace=digest(trajectory))


def observe(src, reverse, times):
    start = tick()
    clocks = {name: dict(choice=[], change=[]) for name in NAMES}
    unique, panels = 0, []
    for seed in SEEDS:
        _, batches = inputs(src, seed)
        cache = {}
        panels.append({name: path(src, batches, name, cache, reverse, clocks[name]) for name in NAMES})
        unique += len(cache)
    times["schedule"] = {name: {k: profile(v) for k, v in row.items()} for name, row in clocks.items()}
    times["rollout"] = elapsed(start)
    return dict(panels=panels, seeds=list(SEEDS), daily=unique)
