"""Only approved in-memory fixtures run through the original SDK harness."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from importlib.metadata import version
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now, process_time_ns as cpu

from host import Controller
from stream_owner import require
from ..consume.local import Approval, PREFETCH
from ..consume.learn import Author
from ..consume.study import cases, teach
from ..consume.engine import catalog, run
from ..timing.measure import delta
from ..trial import offline, state
from .index import Source, oracle
from .wire import Address, Link, Receiver


MODES = "GLUFRCBX"


def open_link(path, author, source, pool, mode, sites):
    link = Link(pool, Receiver(path, author, source))
    link.call("open", mode, sites, dict(demand=True, preview=mode in PREFETCH, complete=mode == "U"))
    return link


async def panel(pool, path, author, source, mode, sites, delay, tasks):
    start = now(), cpu()
    link = open_link(path, author, source, pool, mode, sites)
    startup = delta(start)
    setup = []
    samples, revision = [], 0
    try:
        for task in tasks:
            if revision != task.key.version:
                t = now(), cpu()
                revision = task.key.version
                if revision > 1:
                    link.call("epoch", revision)
                tools = catalog(sites, revision)
                setup.append(delta(t))
            samples.append(await run(link, Address, mode, tools, task, delay, author))
    finally:
        counts = link.call("close")
    result = delta(start)
    require(counts["accepted"] == len(tasks) and
            counts.get("reads", 0) == sum(counts.get(k, 0) for k in ("spec", "direct", "lazy", "warm"))
            and counts.get("spec", 0) == counts.get("unused", 0)+counts.get("taken", 0),
            "miscounted worker")
    result.update(startup=startup, catalog=setup, counts=counts, service=sum(samples),
                  median=median(samples), switched=sum(samples[18:]), messages=link.accounting())
    return result


def control(pool, path, author, source, task):
    link = open_link(path, author, source, pool, "C", 1)
    t = Approval("test", 0, 1, True, True, now()+30_000_000_000)
    link.call("issue", t)
    link.call("propose", t, task.context, None)
    require(author.endpoint.host.withdraw(author.sources[0]) == 1, "teaching withdrawal")
    args = (t, task.context, task.key, 1, task.points, now())
    require(link.call("demand", *args) == task.expected and
            link.call("demand", *args) == task.expected, "retry result")
    link.call("revoke")
    try:
        link.call("demand", *args)
    except PermissionError:
        pass
    else:
        raise AssertionError("replay after withdrawal")
    counts = link.call("close")
    require(counts["accepted"] == counts["replayed"] == counts["stopped"] == 1 and
            counts["invalidated"] == counts["spec"] == 1, "stale work")
    return dict(counts=counts, messages=link.accounting())


async def study(smoke=False):
    out, setup = {}, {}
    total = now(), cpu()
    with TemporaryDirectory() as td, closing(Controller(
            Path(td)/"db", "airline", create=True, clock=lambda: 10)) as host:
        db = Path(td)/"db"
        owner = Author(host)
        with ThreadPoolExecutor(1) as pool:
            pool.submit(now).result(10)
            setup["start"] = delta(total)
            training = await teach(pool, owner, db)
            frozen = state(host)
            for rows in ((4096,) if smoke else (32768, 1048576)):
                t = now(), cpu()
                source = Source(rows)
                setup[f"generate_{rows}"] = delta(t)
                for sites in (1, 6):
                    t = now(), cpu()
                    challenges = [oracle(source, v, approved=True) for v in cases(sites)]
                    setup[f"oracle_{rows}_{sites}"] = delta(t)
                    if sites == 1:
                        first = challenges[0]
                    if smoke:
                        challenges = [challenges[0], challenges[12]]
                    for delay in ((0,) if smoke else (0, 12)):
                        for rep in range(1 if smoke else 2):
                            group = out[f"{rows}_{sites}_{delay}_{rep}"] = {}
                            for mode in MODES[::1 if rep == 0 else -1]:
                                group[mode] = await panel(pool, db, owner, source, mode, sites, delay,
                                                          challenges)
                                require(state(host) == frozen, "unauthorized model change")
            t = now(), cpu()
            audit = control(pool, db, owner, source, first)
            require(sum(host.withdraw(k) for k in owner.sources[1:]+[owner.source]) == 6,
                    "remaining withdrawal")
            require(not host._store._read()[2].any() and not any(v[-1] for v in owner.endpoint.ledger()),
                    "nonzero model")
            setup["revoke_and_control"] = delta(t)
            t = now(), cpu()
        setup["shutdown"] = delta(t)
    setup["all"] = delta(total)
    runs = sum(r["counts"]["accepted"] for group in out.values() for r in group.values())
    return dict(measured=runs, runners=runs+6, control=audit, training=training, setup=setup, panel=out,
                withdrawn=7, numpy=version("numpy"), pydantic=version("pydantic"))


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study()), sort_keys=True, separators=(",", ":")))
