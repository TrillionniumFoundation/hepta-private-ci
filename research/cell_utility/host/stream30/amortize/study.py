"""Full lifecycle of a single authorized teacher set and fresh, independent reference batches."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from importlib.metadata import version
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now, process_time_ns as cpu

import numpy as np
from host import Controller
from stream_owner import require
from ..consume.engine import catalog, run
from ..consume.learn import Author, read_table
from ..consume.local import Key
from ..consume.study import MAP, Task, training
from ..lookup.index import DIM, Source, oracle
from ..lookup.wire import Address
from ..timing.measure import delta
from ..trial import offline, state
from .local import MODES, LEARNED, connect, counted


class Reference(Source):
    def __init__(self, rows, seed):
        self.n, self.slabs, self.probes = rows, {}, {}
        rng = np.random.default_rng(seed)
        for v in (1, 2):
            for s in range(6):
                matrix = rng.integers(256, size=(DIM, rows), dtype=np.uint8)
                probes = rng.integers(256, size=(6, DIM), dtype=np.uint8)
                matrix.flags.writeable = probes.flags.writeable = False
                self.slabs[s, v], self.probes[s, v] = matrix, probes


def tasks(batch):
    # Values generated in a different range than all teaching inputs. No method receives the seed.
    groups = random.Random(63007+batch)
    channels = random.Random(28017+batch)
    inputs = random.Random(39103+batch)
    for run_no in range(4):
        for s, u in zip(groups.sample(range(6), 6), channels.sample(range(6), 6), strict=True):
            j = (MAP[u]+int(run_no == 3)) % 6
            yield Task(u, Key(s, 1+int(run_no >= 2), j), [inputs.randrange(10, 47) for _ in range(4+j)])


def shuffle(rows, delay, b):
    r = random.Random(123799+10000*delay+rows+50*b)
    return r.sample(list(MODES), len(MODES))


async def teach(pool, path, owner):
    start = now(), cpu()
    source = Reference(4096, 691288)
    data = [oracle(source, t, approved=True) for t in training()]
    tools = catalog(1, 1)
    link = connect(pool, path, owner, source, "G", 1)
    try:
        for row in data:
            await run(link, Address, "G", tools, row, 0, owner, owner.allow_teacher())
    finally:
        tally = link.call("close")
    cost = delta(start)
    require(tally["accepted"] == 6, "incomplete teaching")
    cost.update(messages=link.accounting(), counts=tally)
    return cost


def frames(link):
    ledger = link.accounting()
    return [sum(record[k] for record in ledger.values()) for k in range(4)]


async def panel(pool, path, owner, source, mode, delay, batch):
    start = now(), cpu()
    link = connect(pool, path, owner, source, mode, 6)
    loaded = delta(start)
    setup, spent, version_id = [0, 0], [], 0
    try:
        for task in batch:
            if task.key.version != version_id:
                t = now(), cpu()
                version_id = task.key.version
                if version_id > 1:
                    link.call("epoch", version_id)
                tools = catalog(6, version_id)
                setup[0] += now()-t[0]
                setup[1] += cpu()-t[1]
            exposure = "C" if mode in LEARNED else mode
            spent.append(await run(link, Address, exposure, tools, task, delay, owner))
    finally:
        meter = link.call("close")
    cost = delta(start)
    require(meter["accepted"] == len(batch) and meter.get("spec", 0) ==
            meter.get("taken", 0)+meter.get("unused", 0), "accounting")
    require(meter.get("reads", 0) ==
            sum(meter.get(k, 0) for k in ("direct", "warm", "spec", "lazy")), "unexpected read")
    # [wall,cpu,service,switch,load_wall,load_cpu,setup_wall,setup_cpu],
    # [request count,send bytes,reply bytes,round-trip sum], work counts, work durations.
    return [[cost["wall"], cost["cpu"], sum(spent), sum(spent[18:]), loaded["wall"],
             loaded["cpu"], *setup], frames(link),
            [meter.get(k, 0) for k in ("direct", "warm", "lazy", "spec", "taken", "early", "unused",
                                        "right", "wrong", "abstain", "evicted", "obsolete", "hits")]
            +[getattr(link, "missed", 0)+meter.get("late", 0)],
            [sum(meter.get(k+s, 0) for k in ("direct", "warm", "lazy", "spec"))
             for s in ("_ns", "_cpu")]]


def control(pool, path, owner, source, row):
    from ..consume.local import Approval
    link = connect(pool, path, owner, source, "V", 6)
    t = Approval("single", row.key.site, 1, True, True, now()+10**10)
    link.call("issue", t)
    link.call("propose", t, row.context, None)
    require(owner.endpoint.host.withdraw(owner.sources[0]) == 1, "withdraw model")
    args = (t, row.context, row.key, 1, row.points, now())
    require(link.call("demand", *args) == row.expected == link.call("demand", *args), "bad outcome")
    link.call("revoke")
    try:
        link.call("demand", *args)
    except PermissionError:
        pass
    else:
        raise AssertionError("unexpected use")
    meter = link.call("close")
    require(meter["accepted"] == meter["invalidated"] == meter["direct"] == meter["replayed"] == 1,
            "invalidated result")
    return dict(messages=link.accounting(), counts=meter)


async def study(smoke=False):
    total, reports, prep = (now(), cpu()), {}, {}
    with TemporaryDirectory() as td, closing(Controller(
            Path(td)/"db", "airline", create=True, clock=lambda: 10)) as host:
        db = Path(td)/"db"
        owner = Author(host)
        with ThreadPoolExecutor(1) as pool:
            pool.submit(now).result(10)
            prep["start"] = delta(total)
            learned = await teach(pool, db, owner)
            frozen = state(host)
            stats = host._store._read()[2]
            require(read_table(stats) == counted(stats), "different readouts")
            for n in ((4096,) if smoke else (32768, 1048576)):
                for i in range(1 if smoke else 8):
                    t = now(), cpu()
                    source = Reference(n, 697289+i+n)
                    data = [oracle(source, row, approved=True) for row in tasks(i)]
                    prep[f"source_{n}_{i}"] = delta(t)
                    data = [data[0], data[12]] if smoke else data
                    for lag in ((0,) if smoke else (0, 12)):
                        group = reports[f"{n}_{lag}_{i}"] = {}
                        for mode in shuffle(n, lag, i):
                            group[mode] = await panel(pool, db, owner, source, mode, lag, data)
                            require(frozen == state(host), "unauthorized feedback")
            start = now(), cpu()
            audit = control(pool, db, owner, source, data[0])
            require(sum(host.withdraw(k) for k in owner.sources[1:]+[owner.source]) == 6 and
                    not host._store._read()[2].any() and not any(row[-1] for row in owner.endpoint.ledger()),
                    "incomplete source withdrawal")
            prep["withdraw"] = delta(start)
            start = now(), cpu()
        prep["stop"] = delta(start)
    prep["total"] = delta(total)
    measured = sum(len(g)*len(data) for g in reports.values())
    return dict(measured=measured, runners=measured+6, panel=reports, stages=prep, teacher=learned,
                pydantic=version("pydantic"), withdrawn=7, control=audit)


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study()), separators=(",", ":")))
