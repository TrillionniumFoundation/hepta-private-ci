"""Physical deadlines set by the separately authorized local consumer."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from importlib.metadata import version
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from threading import Event
from time import process_time_ns as cpu, perf_counter_ns as now

from host import Controller
from stream_owner import require
from ..amortize.local import connect
from ..amortize.study import Reference, teach, frames
from ..consume.engine import catalog, run
from ..consume.learn import Author
from ..consume.local import Approval
from ..crossover.study import collect, tasks
from ..lookup.index import oracle
from ..lookup.wire import Address
from ..timing.measure import delta
from ..trial import offline, state
from ..admit.channel import Front
from ..lookup.index import Kernel
from ..clockwork.bridge import payload
from .pipe import Consumer
from .delivery import Pickup


KINDS = ("common", "separate")


MODES = ("GS", "GF", "US", "HES", "HEJ", "HEF", "QMS", "QMJ", "QMF")


def order(batch, kind, delay):
    return Random(328173+batch*1000+KINDS.index(kind)*100+delay).sample(MODES, len(MODES))


async def trial(pool, path, owner, source, mode, delay, rows, tools, b, kind):
    learned = mode[0] in "HQ"
    start = now(), cpu()
    mode, order = mode[:-1], mode[-1]
    child = Consumer(path.parent, source.n, b, kind, mode, delay, owner)
    try:
        link = (Front(pool, path, owner, source, mode) if learned else
                connect(pool, path, owner, source, "G", 6))
        remote = Pickup(link, child, learned, delay, order)
        latency, previous = [], 1
        exposure = {"H": "C", "Q": "R"}.get(mode[0], "G")
        try:
            for row in rows:
                if row.key.version != previous:
                    previous = row.key.version
                    remote.epoch(previous)
                latency.append(await run(remote, Address, exposure, tools[previous], row, 0, owner))
                remote.reconcile(latency[-1], terminal=True, approved=True)
        finally:
            try:
                meter = link.call("close")
            finally:
                remote.release()
    finally:
        counts, times, ipc = child.close()
    stats = remote.summary(counts)
    paid = delta(start)
    n = len(rows)
    require(meter["accepted"] == remote.calls == counts["served"] == counts["claimed"] == n
            and not counts.get("declined") and not counts.get("repeat"), "service mismatch")
    history, signals = link.canonical() if learned else (None, [0]*5)
    delivery = link.details() if learned else []
    spec = meter.get("spec", 0)
    correct, wrong = meter.get("right", 0), meter.get("wrong", 0)
    taken = stats.get("taken", {}).get("count", 0)
    require(spec == counts.get("tables", 0) == correct+wrong and
            sum(stats.get(k, {}).get("count", 0) for k in ("taken", "wrong", "late")) == spec and
            taken <= correct and stats.get("wrong", {}).get("count", 0) <= wrong and
            sum(stat["count"] for stat in stats.values()) == n, "unaccounted forecasts")
    if learned:
        require(delivery[0] == delivery[1] == meter["confirmed"] == n and
                not signals[1] and counts.get("direct", 0) == n-taken, "bad training")
    elif mode == "G":
        require(counts["direct"] == n, "missing direct calls")
    else:
        require(counts["warm"] == 36*previous and stats["cached"]["count"] == n, "warm")
    work = [correct, wrong, meter.get("abstain", 0), meter.get("spec_ns", 0),
            getattr(link, "missed", 0)+meter.get("late", 0)]
    return [[paid["wall"], paid["cpu"], sum(latency)], frames(link), delivery, work,
            counts, times, ipc, stats], history


def blocked(pool, path, owner, source, row):
    # Deterministically hold the ordinary producer until after the independent claim succeeds.
    child = Consumer(path.parent, source.n, 0, "common", "HE", 60, owner)
    release, entered = Event(), Event()
    link = Front(pool, path, owner, source, "HE")
    remote = Pickup(link, child, True, 60, "F")
    build = link.site.build

    def held(key, origin):
        entered.set()
        require(release.wait(10), "producer not released")
        return build(key, origin)

    link.site.build = held
    try:
        t = Approval("unit", row.key.site, 1, True, True, now()+10**10)
        remote.submit("issue", t).result(10)
        remote.submit("propose", t, row.context, None)
        require(entered.wait(5), "no producer")
        start = now()
        future = remote.submit("demand", t, row.context, row.key, 1, row.points, start)
        require(future.result(10) == row.expected and not remote.checked.done(), "serial claim")
        latency = now()-start
        release.set()
        remote.reconcile(latency, terminal=False, approved=True)
        meter = link.call("close")
    finally:
        release.set()
        remote.release()
        counts, _, _ = child.close()
    stats = remote.summary(counts)
    require(meter["omitted"] == meter["accepted"] == counts["post_ack"] ==
            stats["late"]["post"] == 1 and not meter.get("confirmed"), "unconfirmed learning")
    return [dict(stats), counts]


def controls(pool, path, owner):
    n = 4096
    source = Reference(n, 180320)
    row = oracle(source, next(tasks(0, "common")), approved=True)
    k = row.key
    result = {"blocked": blocked(pool, path, owner, source, row)}
    for case in ("no_preview", "off", "withdraw"):
        c = Consumer(path.parent, n, 0, "common", "HE", 110, owner)
        try:
            t = Approval("demo", k.site, 1, True, True, now()+10**10)
            args = [t.unit, row.context, vars(k), 1, row.points]
            _, due = c.call("arm", vars(t))
            table = Kernel(n).compute(source.slabs[k.site, 1], source.probes[k.site, 1][k.method],
                                      None)
            c.call("table", [t.unit, k.site, 1, k.method, t.until], payload(table))
            if case == "withdraw":
                require(owner.endpoint.host.withdraw(owner.sources[0]) == 1, "teacher withdrawal")
            else:
                c.set_scope(case)
            require(now() < due, "late setup")
            require(c.call("claim", ["other", *args[1:]]) is None, "mismatched ticket")
            answer = c.call("claim", args)
            if case == "off":
                require(answer is None, "service withdrawn")
            else:
                require(answer[0] == row.expected and answer[5] == "invalid" and
                        answer[:6] == c.call("claim", args)[:6], "wrong fallback")
                c.set_scope("off")
                require(c.call("claim", args) is None, "stale result")
        finally:
            counts, _, _ = c.close()
        stamp, = counts.pop("arrivals")
        require(stamp <= due and ((case == "off" and counts["denied"] == 1) or
                (case != "off" and counts["claimed"] == counts["repeat"] ==
                 counts["direct"] == 1)), "missed control")
        result[case] = counts
    return result


async def study(smoke=False):
    delay = 12
    start = now(), cpu()
    panels, prep = {}, {}
    measured = 0
    with TemporaryDirectory() as td, closing(Controller(
            Path(td)/"db", "airline", create=True, clock=lambda: 10)) as host:
        path = Path(td)/"db"
        owner = Author(host)
        with ThreadPoolExecutor(1) as pool:
            pool.submit(now).result(10)
            prep["start"] = delta(start)
            learned = await teach(pool, path, owner)
            frozen = state(host)
            for b in range(1 if smoke else 6):
                phase = now(), cpu()
                source = Reference(4096 if smoke else 1048576, 180320+b)
                prep["source_"+str(b)] = delta(phase)
                phase = now(), cpu()
                tools = {v: catalog(6, v) for v in (1, 2)}
                prep["tools_"+str(b)] = delta(phase)
                for kind in (("common",) if smoke else KINDS):
                    phase = now(), cpu()
                    rows = [oracle(source, t, approved=True) for t in tasks(b, kind)]
                    prep["oracle_"+kind+str(b)] = delta(phase)
                    if smoke:
                        rows = rows[:2]
                    initial = order(b, kind, delay)
                    records, arms = {}, []
                    before = collect()
                    for mode in initial+initial[::-1]:
                        result, history = await trial(pool, path, owner, source, mode,
                                                      delay, rows, tools, b, kind)
                        if history is not None:
                            require(history == records.setdefault(mode[0], history),
                                    "different forecast or feedback")
                        require(frozen == state(host), "unauthorized teaching")
                        arms.append(result)
                        measured += len(rows)
                    panels[f"{kind}_{b}"] = [initial, before, collect(), arms]
            phase = now(), cpu()
            audit = controls(pool, path, owner)
            require(sum(host.withdraw(k) for k in owner.sources[1:]+[owner.source]) == 6 and
                    not host._store._read()[2].any() and not any(row[-1] for row in owner.endpoint.ledger()),
                    "incomplete withdrawal")
            prep["withdraw"] = delta(phase)
            phase = now(), cpu()
        prep["stop"] = delta(phase)
    prep["total"] = delta(start)
    return dict(delay=delay, measured=measured, runners=measured+6, panel=panels, stages=prep,
                teacher=learned, sdk=version("openai-agents"), withdrawn=7, control=audit)


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study()), separators=(",", ":")))
