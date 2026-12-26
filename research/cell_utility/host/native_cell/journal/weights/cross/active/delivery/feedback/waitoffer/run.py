"""Compare nine independent, sequential SDK replays on the same public tasks."""
import asyncio
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import opaque, require
from ....panel import simulator
from ....tree import answer
from ..bulk.run import opened, single, add
from ..option.planner import primary
from ..option.run import approved, choose, direct, publish, reset, retire
from ..policy import TEST, WORLDS
from ..rebind.run import stale, summary
from ..visible.adapter import Visible
from ..visible.agent import serve
from .offer import Approval, ARMS, FAILURES, select


def stats():
    data = summary()
    data.update(lesson=Counter(), candidates=Counter(), ordinary=Counter(),
                prefix=Counter(), positions=Counter(), gains=Counter())
    return data


def inspect(owner, adapter, meter, before, kind):
    accepted = kind in ("prefix", "extra")
    require(adapter.closed and adapter.served and adapter.learned == accepted
            and meter["terminals"] == meter["learned"] == int(accepted)
            and owner.meter["feedback_n"] == before+int(accepted), "unconfirmed admission")
    if kind in ("deny", "missing", "idle"):
        require(adapter.grant is None and not meter["items"], "denied event read")
    if kind in ("cancel", "expiry"):
        require(adapter.grant is not None and not adapter.observer, "unresolved grant")
        require((kind == "cancel" and meter["items"] == 1 and not meter["terminal_checks"])
                or (kind == "expiry" and meter["terminal_checks"] == 1
                    and meter["late_ns"] >= 0), "wrong interruption")
        _, lease, approval = adapter.grant
        require(adapter.key not in owner.grants and
                not owner.db.execute("SELECT 1 FROM leases WHERE id=?", (opaque(lease),)).fetchone()
                and not owner.db.execute("SELECT 1 FROM cell_approval WHERE id=?",
                                         (opaque(approval),)).fetchone(), "unreleased source")
        meter.update(cleaned=1)


async def ordinary(owner, group, snap, world, x, kind, data):
    task, meter = token_hex(32), Counter()
    t = clock()
    act = choose(owner, group, snap, x, data)
    costs = data["service"]
    costs.update(choice_ns=clock()-t)
    before = owner.meter["feedback_n"]
    req = Approval(kind, lambda: retire(owner, group, snap, data), meter, serve=True)
    adapter = Visible(owner, snap, x, act, task, req, meter)
    market = simulator(world, x)
    t = clock()
    await serve(adapter, market)
    meter.update(sdk_ns=clock()-t)
    inspect(owner, adapter, meter, before, kind)
    n = len(market.actual)
    require(1 <= n == adapter.attempts == meter["actual"] <= 2 and
            market.actual[0] == ("D" if act else "S"), "actual order")
    costs.update(tasks=1, reads=n, misses=n-1, first_d=act, sdk_ns=meter["sdk_ns"])
    if req.started:
        stale(owner, snap)
        t = clock()
        newer = publish(owner, group, data)
        meter.update(rebuild_ns=clock()-t)
        require(newer.count == snap.count+int(adapter.learned), "support changed")
        if not adapter.learned:
            require(newer.bundle.weights == snap.bundle.weights
                    and newer.bundle.pin != snap.bundle.pin, "old support not restored")
            meter.update(restored=1)
        snap = newer
    else:
        owner.check(snap)
    name = {"idle": "ordinary", "prefix": "prefix"}.get(kind, "candidates")
    data[name].update(meter)
    return snap, task if adapter.learned else None, (act, n, adapter.learned)


async def teach(owner, group, snap, world, query, data, *, approved_lesson=False):
    require(approved_lesson is True and query not in TEST and not data["lesson"]["tasks"],
            "one additional grant")
    task = token_hex(32)
    retire(owner, group, snap, data)
    t = clock()
    reads, label = await owner.execute("lesson", query, 0, task, simulator(world, query),
                                       approved=True, observe=True)
    data["lesson"].update(tasks=1, sdk_ns=clock()-t, reads=reads, misses=reads-1)
    require(reads == label+1, "unconfirmed S-first lesson")
    stale(owner, snap)
    return publish(owner, group, data), task


async def epoch(owner, group, plan, arm, world, data, withdraw):
    t = clock()
    snap = publish(owner, group, data)
    require(not snap.count and not approved(owner, snap), "no history permitted")
    data["checks"].update(empty=1)
    sources, log = [], []
    begin = owner.meter.copy()
    slot = query = None
    for i, x in enumerate(plan.inputs):
        if i == 3:
            s = clock()
            slot, query = select(arm, plan, approved(owner, snap))
            data["checks"].update(planner_ns=clock()-s)
        kind = "prefix" if i < 3 else "idle"
        if i == slot:
            data["positions"].update({str(i+1): 1})
            if query is not None:
                snap, task = await teach(owner, group, snap, world, query, data,
                                         approved_lesson=arm == "paid")
                sources.append(task)
            else:
                kind = arm if arm in FAILURES else "extra"
        snap, task, record = await ordinary(owner, group, snap, world, x, kind, data)
        log.append(record)
        if task is not None:
            sources.append(task)
    expected = 3+int(slot is not None and arm not in FAILURES)
    rows = approved(owner, snap)
    delta = owner.meter-begin
    require(len(rows) == len(sources) == expected == delta["feedback_n"] <= 4, "admission limit")
    data["feedback"].update(delta)
    retire(owner, group, snap, data, keep=False)
    if withdraw:
        reset(owner, snap, sources, len(log)+data["lesson"]["tasks"], data)
    data["service"].update(elapsed_ns=clock()-t)
    return slot, query, tuple(log), tuple(rows)


def audit(plan, world, arm, record):
    slot, query, log, final = record
    local = []
    for i, (x, (act, reads, accepted)) in enumerate(zip(plan.inputs, log, strict=True)):
        if i == 3:
            require(select(arm, plan, local) == (slot, query), "nonpublic information")
        if i == slot and query is not None:
            local.append((query, answer(world, query)))
        require(act == direct(local, x), "actual first vs exact rule")
        y = answer(world, x)
        require(reads == 1+int(act != y) and
                accepted == (i < 3 or (i == slot and arm in ("wait", "same", "free"))),
                "actual result or approval")
        if accepted:
            local.append((x, y))
    require(tuple(local) == final, "unapproved support")


async def trial(directory, paths, plans, world, arm):
    start = clock()
    report, records = {}, []
    with opened(directory, *paths, "join") as owner:
        for index, plan in enumerate(plans):
            data = stats()
            with single(paths[1], data["shutdown"]) as group:
                records.append(await epoch(owner, group, plan, arm, world, data, index == 0))
            report[str(index+1)] = data
        tasks = sum(r["service"]["tasks"]+r["lesson"]["tasks"] for r in report.values())
        require(owner.db.execute("SELECT count(*),sum(done) FROM claim").fetchone() == (tasks, tasks),
                "distinct completions")
    report["wall_ns"] = clock()-start
    for plan, record in zip(plans, records, strict=True):
        audit(plan, world, arm, record)
    return report, records


def bounds(counts):
    changes = sorted(int(n) for n, mass in counts.items() for _ in range(mass))
    return [dict(active=k, low=sum(changes[:k]), high=sum(changes[len(changes)-k:]))
            for k in range(len(changes)+1)]


async def panel(root, paths, plans, worlds=WORLDS):
    totals, paired, shifts = {}, {}, Counter()
    for i, world in enumerate(worlds):
        start = i % len(ARMS)
        order = ARMS[start:]+ARMS[:start]
        history, cost = {}, {}
        for arm in (order if (i//len(ARMS)) % 2 == 0 else order[::-1]):
            with TemporaryDirectory(dir=root) as folder:
                report, history[arm] = await trial(Path(folder), paths, plans, world, arm)
            add(totals.setdefault(arm, {}), report)
            cost[arm] = [report[key]["service"]["reads"]+report[key]["lesson"]["reads"]
                         for key in ("1", "2")]
        for part in range(2):
            at = history["wait"][part][0]
            first = history["paid"][part][0]
            require(first == history["same"][part][0] and
                    ((first is None and at is None) or
                     (first is not None and at is not None and at >= first)), "moved earlier")
            for arm in FAILURES:
                require(history[arm][part][0] == at and
                        history[arm][part][2:] == history["base"][part][2:], "failed branch differs")
            delta = cost["base"][part]-cost["wait"][part]
            if at is not None:
                shifts.update({str(delta): 1})
            else:
                require(delta == 0, "unmatched service")
        for arm in ARMS:
            for key in ("base", "paid"):
                diff = sum(cost[key])-sum(cost[arm])
                paired.setdefault(arm+"_vs_"+key, Counter()).update({str(diff): 1})
    return dict(arms=totals, paired=paired, accepted_changes=shifts, selective=bounds(shifts))


def run(*programs):
    require(version("openai-agents") == "0.28.0", "SDK version")
    t = clock()
    plans = primary()
    prep = clock()-t
    with TemporaryDirectory() as tmp, offline():
        result = asyncio.run(panel(tmp, tuple(map(Path, programs)), plans))
    return dict(elapsed_ns=clock()-t, prep_ns=prep, **result)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
