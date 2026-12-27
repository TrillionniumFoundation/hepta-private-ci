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

from host import Controller
from stream_owner import require
from ..amortize.study import Reference, teach, frames
from ..consume.engine import catalog, run
from ..consume.learn import Author
from ..consume.local import Approval
from ..crossover.study import collect, tasks
from ..lookup.index import oracle
from ..lookup.wire import Address
from ..timing.measure import delta
from ..trial import offline, state
from .link import Session, Hint, open_host
from .worker import MODES


KINDS = ("common", "separate")


def order(batch, kind, delay):
    return Random(558710+batch*1000+KINDS.index(kind)*100+delay).sample(MODES, len(MODES))


async def trial(pool, path, owner, source, mode, delay, rows, tools, child):
    learned = mode != "G"
    start = now(), cpu()
    child.begin(mode, delay, owner)
    try:
        link = open_host(pool, path, owner, source, mode)
        remote = Hint(link, child, mode, delay)
        latency, previous = [], 1
        exposure = "R"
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
        counts, times, ipc = child.end()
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
            sum(stats.get(k, {}).get("count", 0) for k in ("taken", "wrong", "late", "busy")) == spec and
            taken <= correct and stats.get("wrong", {}).get("count", 0) <= wrong and
            sum(stat["count"] for stat in stats.values()) == n, "unaccounted forecasts")
    if learned:
        require(delivery[0] == delivery[1] == meter["confirmed"] == n and
                not signals[1] and counts.get("direct", 0) == n-taken, "bad training")
    else:
        require(counts["direct"] == n, "missing direct calls")
    require(meter.get("reads", 0) == (spec if mode == "T" else 0) and
            counts.get("vectors", 0) <= spec <= n, "request budget")
    work = [correct, wrong, meter.get("abstain", 0), meter.get("spec_ns", 0),
            getattr(link, "missed", 0)+meter.get("late", 0)]
    return [[paid["wall"], paid["cpu"], sum(latency)], frames(link), delivery, work,
            counts, times, ipc, stats], history


def ordinary(pool, path, owner, source, child):
    child.begin("Q", 80)
    link = open_host(pool, path, owner, source, "Q")
    remote = Hint(link, child, "Q", 80)
    try:
        for i, task in enumerate(list(tasks(0, "common"))[:7]):
            row = oracle(source, task, approved=True)
            t = Approval(str(i), row.key.site, 1, True, True, now()+10**10)
            remote.submit("issue", t).result(10)
            remote.submit("propose", t, row.context, None)
            remote.proposal.result(10)
            if i == 6:
                require(len(link.site.policy.units) == 6 and link.site.meter["spec"] == 1,
                        "no pending history")
                remote.withdraw("0")
                require(not link.site.policy.units and now() < remote.due, "late removal")
            stamp = now()
            result = remote.submit("demand", t, row.context, row.key, 1, row.points, stamp)
            require(result.result(10) == row.expected, "wrong demand")
            remote.reconcile(now()-stamp, terminal=True, approved=i < 6)
        meter = link.call("close")
    finally:
        remote.release()
        counts, _, _ = child.end()
    stats = remote.summary(counts)
    require(meter["confirmed"] == 6 and meter["omitted"] == meter["cleared"] == 1
            and "taken" not in stats and counts["direct"] == counts["claimed"] == 7,
            "retained source")
    return [dict(stats), counts]


def controls(pool, path, owner):
    n = 4096
    source = Reference(n, 180320)
    row = oracle(source, next(tasks(0, "common")), approved=True)
    k = row.key
    child = Session(path.parent, n, 0, "common", True)
    try:
        result = {"ordinary": ordinary(pool, path, owner, source, child)}
        for case in ("match", "reuse", "late", "off", "withdraw"):
            child.begin("H", 80, owner)
            t = Approval("unit", k.site, 1, True, True, now()+10**10)
            _, due = child.call("arm", vars(t))
            args = [t.unit, row.context, vars(k), 1, row.points]
            if case == "late":
                sleep(.13)
            if case != "reuse":
                child.call("table", [t.unit, k.site, 1, k.method, t.until])
            if case == "off":
                child.set_scope("off")
            if case == "withdraw":
                sleep(.02)
                require(owner.endpoint.host.withdraw(owner.sources[0]) == 1, "source")
            require((now() > due) == (case == "late"), "control order")
            require(child.call("claim", ["other", *args[1:]]) is None, "wrong claim")
            reply = child.call("claim", args)
            if case == "off":
                require(reply is None, "revoked")
            else:
                require(reply[0] == row.expected and child.call("claim", args)[:6] == reply[:6],
                        "wrong result or duplicate")
                if case == "withdraw":
                    require(reply[5] in ("invalid", "busy"), "used old prediction")
                else:
                    require(reply[5] == dict(match="taken", reuse="missing", late="late")[case],
                            "unexpected candidate use")
            counts, _, _ = child.end()
            counts.pop("arrivals")
            require((case == "off" and counts["denied"] == 1) or
                    (case != "off" and counts["claimed"] == counts["repeat"] ==
                     counts["served"] == 1), "duplicate work")
            result[case] = counts
    finally:
        child.close()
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
                    phase = now(), cpu()
                    child = Session(path.parent, source.n, b, kind, True)
                    opened = delta(phase)
                    try:
                        for mode in initial+initial[::-1]:
                            result, history = await trial(pool, path, owner, source, mode,
                                                          delay, rows, tools, child)
                            if history is not None:
                                key = "Q" if mode == "T" else mode
                                require(history == records.setdefault(key, history),
                                        "different forecast or feedback")
                                if "ordinary" in records:
                                    require(records["ordinary"] == [t[2:] for t in history
                                            if t[0] == "service"], "different ordinary results")
                                else:
                                    records["ordinary"] = [t[2:] for t in history if t[0] == "service"]
                            require(frozen == state(host), "unauthorized teaching")
                            arms.append(result)
                            measured += len(rows)
                    finally:
                        phase = now(), cpu()
                        summary, usage, traffic = child.close()
                        stopped = delta(phase)
                    require(summary["trials"] == len(arms) and
                            sum(t[5]["cpu"] for t in arms) <= usage["cpu"], "process metering")
                    panels[f"{kind}_{b}"] = [initial, before, collect(), arms,
                                             [opened, stopped, usage, traffic]]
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
