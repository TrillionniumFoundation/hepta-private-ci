"""Physical deadlines set by the separately authorized local consumer."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from importlib.metadata import version
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from time import process_time_ns as cpu, perf_counter_ns as now, sleep
import sys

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
from .bridge import Bridge, Child, payload


KINDS = ("common", "separate")


MODES = ("G", "L", "U", "HM", "HE", "QM", "QE")


def order(batch, kind, delay):
    return Random(632813+batch*1000+KINDS.index(kind)*100+delay).sample(MODES, len(MODES))


async def trial(pool, path, owner, source, mode, delay, rows, tools, b, kind):
    learned = mode[0] in "HQ"
    start = now(), cpu()
    child = Child(path.parent, source.n, b, kind, mode, delay, owner)
    try:
        link = (Front(pool, path, owner, source, mode) if learned else
                connect(pool, path, owner, source, "G", 6))
        remote = Bridge(link, child, learned, delay)
        latency, previous = [], 1
        exposure = {"H": "C", "Q": "R"}.get(mode[0], "G")
        try:
            for row in rows:
                if row.key.version != previous:
                    previous = row.key.version
                    remote.epoch(previous)
                latency.append(await run(remote, Address, exposure, tools[previous], row, 0, owner))
                if learned:
                    link.finish(terminal=True, approved=True)
        finally:
            try:
                meter = link.call("close")
            finally:
                remote.release()
    finally:
        counts, times, ipc = child.close()
    paid = delta(start)
    n = len(rows)
    require(meter["accepted"] == remote.calls == counts["served"] == counts["claimed"] == n
            and not counts.get("declined") and not counts.get("repeat"), "service mismatch")
    history, signals = link.canonical() if learned else (None, [0]*5)
    delivery = link.details() if learned else []
    spec = meter.get("spec", 0)
    correct, wrong = meter.get("right", 0), meter.get("wrong", 0)
    stats = remote.stats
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
    elif mode == "L":
        require(counts["lazy"] == stats["built"]["count"], "missing builds")
    else:
        require(counts["warm"] == 36*previous and stats["cached"]["count"] == n, "warm")
    work = [correct, wrong, meter.get("abstain", 0), meter.get("spec_ns", 0),
            getattr(link, "missed", 0)+meter.get("late", 0)]
    return [[paid["wall"], paid["cpu"], sum(latency)], frames(link), delivery, work,
            counts, times, ipc, stats], history


def cancel_ordinary(pool, path, owner):
    source = Reference(4096, 180320)
    rows = [oracle(source, r, approved=True) for r in list(tasks(0, "common"))[:7]]
    child = Child(path.parent, source.n, 0, "common", "QE", 65)
    link = Front(pool, path, owner, source, "QE")
    remote = Bridge(link, child, True, 65)
    try:
        for i, row in enumerate(rows):
            t = Approval(str(i), row.key.site, 1, True, True, now()+10**10)
            remote.submit("issue", t).result(10)
            remote.submit("propose", t, row.context, None).result(10)
            if i == 6:
                require(len(link.site.policy.units) == 6 and link.site.meter["spec"] == 1,
                        "no approved pending prediction")
                remote.withdraw("0")
                require(not link.site.policy.units and now() < remote.due, "late withdrawal")
            future = remote.submit("demand", t, row.context, row.key, 1, row.points, now())
            require(future.result(10) == row.expected, "ordinary service failure")
            link.finish(terminal=True, approved=i < 6)
        meter = link.call("close")
    finally:
        remote.release()
        counts, _, _ = child.close()
    require(meter["confirmed"] == 6 and meter["cleared"] == meter["omitted"] == 1 and
            counts["tables"] == remote.stats["invalid"]["count"] == 1 and
            counts["claimed"] == counts["direct"] == 7, "ordinary withdrawal")
    return [dict(remote.stats), counts]


def controls(pool, path, owner):
    n = 4096
    source = Reference(n, 180320)
    row = oracle(source, next(tasks(0, "common")), approved=True)
    k = row.key
    result = {"ordinary": cancel_ordinary(pool, path, owner)}
    for mode, case in (("G", "pause"), ("G", "off"), ("QE", "no_preview"),
                       ("QE", "late"), ("HE", "withdraw")):
        c = Child(path.parent, n, 0, "common", mode, 90, owner)
        try:
            t = Approval("unit", k.site, 1, True, mode != "G", now()+10**10)
            claim = [t.unit, row.context, vars(k), 1, row.points]
            _, due = c.call("arm", vars(t))
            if mode != "G":
                table = Kernel(n).compute(source.slabs[k.site, 1], source.probes[k.site, 1][k.method],
                                          None)
                if case == "late":
                    sleep(.16)
                c.call("table", [t.unit, k.site, 1, k.method, t.until], payload(table))
                if case == "withdraw":
                    require(owner.endpoint.host.withdraw(owner.sources[0]) == 1, "withdrawal")
                if case == "no_preview":
                    c.set_scope(case)
            if case == "off":
                c.set_scope(case)
            if case == "pause":
                # Do not even start a claim while the active host is suspended.
                sleep(.16)
                resume = now()
            if case not in ("pause", "late"):
                require(now() < due, "test setup late")
            require(c.call("claim", ["other", *claim[1:]]) is None, "identity mismatch")
            reply = c.call("claim", claim)
            if case == "off":
                require(reply is None, "inactive service")
                result[case] = []
            else:
                label = {"pause": "missing", "late": "late"}.get(case, "invalid")
                require(reply[0] == row.expected and reply[5] == label and
                        c.call("claim", claim)[:6] == reply[:6], "incorrect fallback or repeat")
                if case == "pause":
                    require(reply[3] < resume, "blocked consumer")
                c.set_scope("off")
                require(c.call("claim", claim) is None, "stale service")
                result[case] = [label, reply[3]-due, resume-due if case == "pause" else None]
        finally:
            counts, _, _ = c.close()
        require((case == "off" and counts["denied"] == 1 and not counts.get("served")) or
                (case != "off" and counts["claimed"] == counts["served"] == counts["repeat"] ==
                 counts["direct"] == 1), "duplicate or suppressed service")
        result[case].append(counts)
    return result


async def study(delay, smoke=False):
    require(delay in (2, 6, 12), "unregistered cutoff")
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
        print(json.dumps(asyncio.run(study(int(sys.argv[1]))), separators=(",", ":")))
