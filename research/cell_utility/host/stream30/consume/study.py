"""Matched, explicitly synthetic workloads. Settings and all controls are fixed in PLAN."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
from importlib.metadata import version
import json
from pathlib import Path
import random
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now, process_time_ns as cpu

from host import Controller
from stream_owner import require
from ..trial import offline, state
from ..timing.measure import delta
from .engine import catalog, run
from .controls import control
from .learn import Author, create, read_table, stop
from .local import Key, METHODS, SIZE


MAP = (2, 5, 1, 4, 0, 3)


@dataclass(frozen=True)
class Task:
    context: int
    key: Key
    points: list

    @property
    def expected(self):
        # Independent formula: base times total plus slope times the first moment.
        k = self.key
        return (k.version + 1 + k.site)*sum(self.points) + (
            k.method+1)*sum(j*self.points[j] for j in range(len(self.points)))


def training():
    return [Task(i, Key(0, 1, method), [i+1]*(4+method)) for i, method in enumerate(MAP)]


def cases(sites):
    contexts = random.Random(731489)
    partitions = random.Random(9183)
    for block in range(4):
        order = list(range(SIZE))
        users = list(range(SIZE))
        contexts.shuffle(order)
        partitions.shuffle(users)
        for site, context in zip(users, order, strict=True):
            method = (MAP[context]+int(block == 3)) % SIZE
            key = Key(site % sites, 1+int(sites > 1 and block >= 2), method)
            yield Task(context, key, [10+((j+block*7+context) % 29) for j in range(4+method)])


def breakdown(owner):
    total, atoms = owner.parts()
    labels = read_table(total)
    rows = list(cases(1))

    def score(table):
        changes = sum(a != b for a, b in zip(labels, table, strict=True))
        return dict(different=changes, abstain=sum(table[r.context] is None for r in rows),
                    main=sum(table[r.context] == r.key.method for r in rows[:18]),
                    shifted=sum(table[r.context] == r.key.method for r in rows[18:]))

    return dict(prefix=[score(read_table(sum(atoms[:i], total*0))) for i in range(7)],
                omit=[score(read_table(total-v)) for v in atoms])


async def teach(pool, owner, db):
    start = now(), cpu()
    service = pool.submit(create, db, owner, "D", 1).result(10)
    tools = catalog(1, 1)
    stages, trial_costs = dict(setup=delta(start)), []
    try:
        for row in training():
            first = now(), cpu()
            await run(pool, service, "D", tools, row, 0, owner, owner.allow_teacher())
            trial_costs.append(delta(first))
    finally:
        pool.submit(stop, service).result(10)
    stages["total"] = delta(start)
    stages["units"] = trial_costs
    require(owner.endpoint.host._store._read()[2][:, 64, 64].sum() == 18, "missing supervision")
    return stages


async def panel(pool, owner, db, mode, sites, delay, tasks):
    start = now(), cpu()
    service = pool.submit(create, db, owner, mode, sites).result(10)
    try:
        deploy = delta(start)
        times = []
        build = now(), cpu()
        tools = catalog(sites, 1)
        setup = [delta(build)]
        version_id = 1
        for row in tasks:
            if row.key.version != version_id:
                begin = now(), cpu()
                version_id = row.key.version
                pool.submit(service.epoch, version_id).result(10)
                tools = catalog(sites, version_id)
                setup.append(delta(begin))
            times.append(await run(pool, service, mode, tools, row, delay, owner))
    finally:
        meter = pool.submit(stop, service).result(10)
    results = delta(start)
    require(len(tasks) == meter["accepted"] and meter["replayed"] == 0 and
            meter["spec"] == meter["taken"]+meter["unused"] and meter["peak"] <=
            (SIZE*sites if mode == "U" else SIZE), "service or work accounting")
    results.update(startup=deploy, catalog=setup, service_total=sum(times),
                   service_median=median(times), first_part=sum(times[:18]), shifted=sum(times[18:]),
                   meter=dict(meter))
    return results


async def measure(smoke=False):
    started = now(), cpu()
    with TemporaryDirectory() as td, closing(Controller(
            Path(td)/"db", "airline", create=True, clock=lambda: 10)) as host:
        db = Path(td)/"db"
        owner = Author(host)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(now).result(10)
            common = {"start": delta(started)}
            stages = await teach(pool, owner, db)
            first = now(), cpu()
            attribution = breakdown(owner)
            common["ablation"] = delta(first)
            before = state(host)
            results = {}
            first = now(), cpu()
            for sites in ((SIZE,) if smoke else (1, SIZE)):
                rows = list(cases(sites))
                for delay in ((0,) if smoke else (0, 12)):
                    if smoke:
                        rows = [rows[0], rows[12]]
                    for r in range(1 if smoke else 2):
                        group = results[f"{sites}_{delay}_{r}"] = {}
                        for mode in METHODS[::1 if r == 0 else -1]:
                            group[mode] = await panel(pool, owner, db, mode, sites, delay, rows)
                            require(before == state(host), "changed during scoring")
            common["panel"] = delta(first)
            first = now(), cpu()
            audit = control(pool, db, owner, host, training()[0])
            common["control_and_first_withdraw"] = delta(first)
            first = now(), cpu()
            require(sum(host.withdraw(k) for k in owner.sources[1:]+[owner.source]) == 6,
                    "missing revocation")
            require(not host._store._read()[2].any() and not any(v[-1] for v in owner.endpoint.ledger()),
                    "residual model")
            common["withdraw"] = delta(first)
            first = now(), cpu()
        common["close"] = delta(first)
    common["total"] = delta(started)
    measured = sum(v["meter"]["accepted"] for g in results.values() for v in g.values())
    return dict(measured=measured, runners=measured+6, withdrawn=7, pydantic=version("pydantic"),
                training=stages, common=common, panel=results, ablation=attribution, control=audit)


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(measure()), sort_keys=True, separators=(",", ":")))
