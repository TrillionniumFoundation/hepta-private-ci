"""Two complete execution orders, same authorized tasks and independent synthetic service."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from importlib.metadata import version
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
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
from .channel import Front


KINDS = ("common", "separate")


def order(batch, kind, delay):
    models = "HQ" if kind == "common" else "H"
    paths = ["G", "I"]+[m+a+stop for m in models for a in "SAME" for stop in ("", "+")]
    return Random(853710+batch*1000+KINDS.index(kind)*100+delay).sample(paths, len(paths))


async def trial(pool, path, owner, source, mode, delay, rows, tools):
    learned = mode[0] in "HQ"
    start = now(), cpu()
    link = (Front(pool, path, owner, source, mode) if learned else
            connect(pool, path, owner, source, mode, 6))
    latency, previous = [], 1
    exposure = {"H": "C", "Q": "R"}.get(mode[0], mode)
    try:
        for row in rows:
            if row.key.version != previous:
                previous = row.key.version
                link.call("epoch", previous)
            latency.append(await run(link, Address, exposure, tools[previous], row, delay, owner))
            if learned:
                link.finish(terminal=True, approved=True)
    finally:
        try:
            meter = link.call("close")
        finally:
            if learned:
                link.release()
    paid = delta(start)
    require(meter["accepted"] == len(rows), "unfinished tasks")
    history, signals = link.canonical() if learned else (None, [0]*5)
    times = link.measure() if learned else []
    traffic = frames(link)
    delivery = link.details() if learned else []
    work = [meter.get(k, 0) for k in ("right", "wrong", "abstain", "early", "reads", "spec", "unused")]
    work.append(getattr(link, "missed", 0)+meter.get("late", 0))
    require(work[4] == len(rows)+signals[4]-signals[3] and
            work[5] == work[0]+work[1] and work[1] == work[6], "wrong scanning")
    if learned:
        require(delivery[0] == delivery[1] == len(rows) == meter["confirmed"], "unconfirmed")
        require(signals[1] == (len(rows) if mode.endswith("+") else 0), "wrong readiness")
        require(traffic[0] == 3+3*len(rows)-delivery[2]+
                link.accounting().get("propose", [0])[0], "unexpected sends")
        require(len(history) == 2*len(rows)+2, "incomplete trace")
    return [[paid["wall"], paid["cpu"], sum(latency), sum(latency[18:])],
            traffic, delivery, work, signals, times], history


def controls(pool, path, owner, source, row):
    links = {mode: Front(pool, path, owner, source, mode) for mode in ("HE", "HE+")}
    jobs, report = {}, {}
    for mode, w in links.items():
        for i in (1, 2):
            t = Approval(str(i), row.key.site, 1, True, True, now()+10**10)
            w.call("issue", t)
            if i == 2:
                w.flush()
                require(w.site.meter["reads"] == 1 and len(w.site.policy.units) == 1,
                        "admission read")
                w.withdraw("1")
                require(not w.site.policy.units and not w.site.cache, "stale evidence")
            w.call("propose", t, row.context, None)
            args = t, row.context, row.key, 1, row.points, now()
            if i == 1:
                require(w.call("demand", *args) == row.expected, "initial control")
                w.finish(terminal=True, approved=True)
        jobs[mode] = args
    require(owner.endpoint.host.withdraw(owner.sources[0]) == 1, "prior not removed")
    for mode, w in links.items():
        args = jobs[mode]
        require(w.call("demand", *args) == row.expected == w.call("demand", *args),
                "wrong fallback or replay")
        w.finish(terminal=True, approved=True)
        w.call("revoke")
        try:
            w.call("demand", *args)
        except PermissionError:
            pass
        else:
            raise AssertionError("service permission")
        meter = w.call("close")
        w.release()
        require(meter["accepted"] == 2 and all(meter[k] == 1 for k in
                ("confirmed", "cleared", "invalidated", "omitted", "replayed", "direct")),
                "control counts")
        report[mode] = dict(frames=frames(w), delivery=w.details(), signals=w.signals,
                            counts=meter)
    return report


async def study(smoke=False):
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
                groups = {kind: [oracle(source, t, approved=True) for t in tasks(b, kind)]
                          for kind in KINDS}
                prep["source_"+str(b)] = delta(phase)
                phase = now(), cpu()
                tools = {v: catalog(6, v) for v in (1, 2)}
                prep["tools_"+str(b)] = delta(phase)
                for kind in (("common",) if smoke else KINDS):
                    rows = groups[kind]
                    if smoke:
                        rows = [rows[i] for i in (0, 1, 12, 13)]
                    for delay in ((0,) if smoke else (0, 12)):
                        initial = order(b, kind, delay)
                        records, arms = {}, []
                        schedule = initial+initial[::-1]
                        before = collect()
                        for mode in schedule:
                            result, history = await trial(pool, path, owner, source, mode,
                                                          delay, rows, tools)
                            if history is not None:
                                require(history == records.setdefault(mode[0], history),
                                        "changed ordinary history or raw choice")
                            require(frozen == state(host), "changed teaching")
                            arms.append(result)
                            measured += len(rows)
                        panels[f"{kind}_{delay}_{b}"] = [initial, before, collect(), arms]
            phase = now(), cpu()
            audit = controls(pool, path, owner, source, rows[0])
            require(sum(host.withdraw(k) for k in owner.sources[1:]+[owner.source]) == 6 and
                    not host._store._read()[2].any() and not any(row[-1] for row in owner.endpoint.ledger()),
                    "grant withdrawal")
            prep["withdraw"] = delta(phase)
            phase = now(), cpu()
        prep["stop"] = delta(phase)
    prep["total"] = delta(start)
    return dict(measured=measured, runners=measured+6, panel=panels, stages=prep,
                teacher=learned, sdk=version("openai-agents"), withdrawn=7, control=audit)


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study()), separators=(",", ":")))
