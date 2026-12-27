"""Counterbalanced crossover. All user-facing sources and services are synthetic and offline."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import gc
from importlib.metadata import version
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now, process_time_ns as cpu

from host import Controller
from stream_owner import require
from ..amortize.study import Reference, teach, frames
from ..consume.engine import catalog, run
from ..consume.learn import Author
from ..consume.local import Key
from ..consume.study import MAP, Task
from ..envelope.study import controls
from ..lookup.index import oracle
from ..lookup.wire import Address
from ..timing.measure import delta
from ..trial import offline, state
from .clock import Clocked, Cycles


KINDS = ("common", "separate")
CONDITIONS = [(m, k, wait) for m in "HQR" for k in KINDS
              for wait in ((12, 0) if m == "H" else (12,))]


def schedule(batch):
    random = Random(881781+batch)
    for idx in random.sample(range(8), 8):
        for manual in random.sample([True, False], 2):
            first = Random(714017+idx*10+int(manual)).sample(range(6), 3)
            yield (*CONDITIONS[idx], manual, "SMMS" if batch in first else "MSSM")


def tasks(batch, kind):
    positions, channels = Random(142807+batch), Random(732573+batch)
    values, change = Random(835033+batch), Random(296347+batch)
    offsets = ([(4, 1, 3, 2, 0, 5)[batch]]*6 if kind == "common"
               else [change.randrange(6) for _ in range(6)])
    for r in range(4):
        for site, entry in zip(positions.sample(range(6), 6), channels.sample(range(6), 6), strict=True):
            method = (MAP[entry]+(offsets[entry] if r == 3 else 0)) % 6
            points = [values.randrange(12, 45) for _ in range(9)]
            yield Task(entry, Key(site, 1+int(r >= 2), method), points[:4+method])


def collect():
    start = now(), cpu()
    count = gc.collect()
    return [now()-start[0], cpu()-start[1], count]


async def execute(pool, path, owner, source, mode, arm, delay, rows, tools):
    link = Clocked(pool, path, owner, source, mode, arm)
    latency, last = [], 1
    try:
        for row in rows:
            if last != row.key.version:
                last = row.key.version
                link.call("epoch", last)
            latency.append(await run(link, Address, "C" if mode == "H" else "R",
                                     tools[last], row, delay, owner))
            link.finish(terminal=True, approved=True)
    finally:
        try:
            meter = link.call("close")
        finally:
            link.release()
    count = len(rows)
    receipt = link.details()
    require(meter["accepted"] == count == meter["confirmed"] == receipt[0] == receipt[1],
            "feedback count")
    require(meter["reads"] == count+meter.get("wrong", 0) and
            meter.get("spec", 0) == meter.get("taken", 0)+meter.get("unused", 0), "scan identity")
    costs = frames(link)
    require(costs[0] == 3+3*count-receipt[2], "traffic")
    work = [meter.get(k, 0) for k in ("right", "wrong", "abstain", "early", "reads")]
    work.append(link.missed+meter.get("late", 0))
    data = [sum(latency), sum(latency[18:]), costs, receipt, work, link.measure()]
    return data, link.receiver.trace


async def block(pool, path, owner, source, mode, order, delay, rows, tools, manual, previous):
    before = collect()
    prices = []
    for arm in order:
        start = now(), cpu()
        with Cycles(manual) as stats:
            values, trace = await execute(pool, path, owner, source, mode, arm, delay, rows, tools)
            await asyncio.sleep(0)
        time = [now()-start[0], cpu()-start[1]]
        require(len(trace) == 2*len(rows)+2, "incomplete history")
        if previous is None:
            previous = trace
        require(previous == trace, "different history")
        prices.append([time, stats.counts, *values])
    return [order, before, collect(), prices], previous


async def study(smoke=False):
    started = now(), cpu()
    panels, prep = {}, {}
    with TemporaryDirectory() as td, closing(Controller(
            Path(td)/"db", "airline", create=True, clock=lambda: 10)) as host:
        path = Path(td)/"db"
        owner = Author(host)
        with ThreadPoolExecutor(1) as pool:
            pool.submit(now).result(10)
            prep["start"] = delta(started)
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
                records = {}
                for mode, kind, wait, manual, order in schedule(b):
                    if smoke and (mode, kind, wait) not in (("H", "common", 0), ("Q", "separate", 12)):
                        continue
                    rows = groups[kind]
                    if smoke:
                        rows = [rows[i] for i in (0, 1, 12, 13)]
                    key = mode, kind, wait
                    report, records[key] = await block(pool, path, owner, source, mode, order, wait,
                                                       rows, tools, manual, records.get(key))
                    require(frozen == state(host), "changed initial teaching")
                    panels[f"{mode}_{kind}_{wait}_{int(manual)}_{b}"] = report
            phase = now(), cpu()
            audit = controls(pool, path, owner, source, rows[0])
            require(sum(host.withdraw(k) for k in owner.sources[1:]+[owner.source]) == 6 and
                    not host._store._read()[2].any() and not any(row[-1] for row in owner.endpoint.ledger()),
                    "grant withdrawal")
            prep["withdraw"] = delta(phase)
            phase = now(), cpu()
        prep["stop"] = delta(phase)
    prep["total"] = delta(started)
    measured = 4*len(panels)*len(rows)
    return dict(measured=measured, runners=measured+6, panel=panels, sequence=list(panels),
                stages=prep, teacher=learned, sdk=version("openai-agents"), withdrawn=7, control=audit,
                thresholds=list(gc.get_threshold()))


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study()), separators=(",", ":")))
