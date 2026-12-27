"""Authorized synthetic SDK, no live connections. Predeclared local shift experiment."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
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
from ..consume.local import Approval, Key
from ..consume.study import MAP, Task
from ..lookup.index import oracle
from ..lookup.wire import Address
from ..timing.measure import delta
from ..trial import offline, state
from .feedback import MODES, TEACH, CONFIRM, open_service
from .finite import exact


KINDS = ("common", "separate")
COMMON = (3, 0, 2, 5, 1, 4)


def tasks(batch, kind):
    require(kind in KINDS, "unknown workload")
    positions, channels = Random(19807+batch), Random(25373+batch)
    values, change = Random(83403+batch), Random(53249+batch)
    offsets = ([COMMON[batch]]*6 if kind == "common"
               else [change.randrange(6) for _ in range(6)])
    for r in range(4):
        for site, entry in zip(positions.sample(range(6), 6), channels.sample(range(6), 6), strict=True):
            method = (MAP[entry]+(offsets[entry] if r == 3 else 0)) % 6
            points = [values.randrange(12, 45) for _ in range(9)]
            yield Task(entry, Key(site, 1+int(r >= 2), method), points[:4+method])


def shuffle(kind, delay, batch):
    return Random(29419+delay*100+1000*KINDS.index(kind)+batch).sample(list(MODES), len(MODES))


async def trial(pool, path, owner, source, mode, delay, rows):
    start = now(), cpu()
    link = open_service(pool, path, owner, source, mode)
    loaded = delta(start)
    setup = [0, 0]
    last = 0
    latency = []
    try:
        for row in rows:
            if row.key.version != last:
                change = now(), cpu()
                last = row.key.version
                if last > 1:
                    link.call("epoch", last)
                tools = catalog(6, last)
                setup[0] += now()-change[0]
                setup[1] += cpu()-change[1]
            exposure = "C" if mode in TEACH else ("R" if mode in CONFIRM else mode)
            # run returns only after the tool, the independent result and SDK completion are checked.
            latency.append(await run(link, Address, exposure, tools, row, delay, owner))
            if mode in CONFIRM:
                require(link.complete(terminal=True, approved=True), "feedback not admitted")
    finally:
        meter = link.call("close")
    cost = delta(start)
    require(meter["accepted"] == len(rows) and meter.get("confirmed", 0) ==
            (len(rows) if mode in CONFIRM else 0), "service count")
    hits, misses, extra = (meter.get(k, 0) for k in ("taken", "direct", "unused"))
    require(hits+misses == len(rows) and hits+extra == meter.get("spec", 0) and
            meter["reads"] == len(rows)+extra and extra == meter.get("wrong", 0), "scan identity")
    counts = [meter.get(k, 0) for k in ("right", "wrong", "abstain", "spec", "taken", "early",
                                       "unused", "direct", "reads", "row_bytes", "confirmed")]
    counts.append(getattr(link, "missed", 0)+meter.get("late", 0))
    return [[cost["wall"], cost["cpu"], sum(latency), sum(latency[18:]),
             loaded["wall"], loaded["cpu"], *setup], frames(link),
            link.accounting().get("confirm", [0]*4), counts]


def controls(pool, path, owner, source, row):
    link = open_service(pool, path, owner, source, "H")
    try:
        for i, (terminal, approved) in enumerate(((False, True), (True, False), (True, True))):
            t = Approval(str(i), row.key.site, 1, True, True, now()+10**10)
            link.call("issue", t)
            link.call("propose", t, row.context, None)
            args = t, row.context, row.key, 1, row.points, now()
            require(link.call("demand", *args) == row.expected, "bad control service")
            require(link.complete(terminal=terminal, approved=approved) == (terminal and approved),
                    "incorrect receipt")
            require(not link.complete(terminal=terminal, approved=approved), "repeated receipt")
        require(link.call("forget", t.unit), "ordinary withdrawal")
        require(not link.complete(terminal=True, approved=True), "repeated after withdrawal")
        t = Approval("next", row.key.site, 1, True, True, now()+10**10)
        link.call("issue", t)
        link.call("propose", t, row.context, None)
        require(owner.endpoint.host.withdraw(owner.sources[0]) == 1, "prior withdrawal")
        args = t, row.context, row.key, 1, row.points, now()
        require(link.call("demand", *args) == row.expected == link.call("demand", *args),
                "post-withdrawal control")
        require(not link.complete(terminal=True, approved=True), "stale feedback")
        link.call("revoke")
        try:
            link.call("demand", *args)
        except PermissionError:
            pass
        else:
            raise AssertionError("revoked service")
    finally:
        meter = link.call("close")
    for key, wanted in dict(accepted=4, confirmed=1, omitted=3, repeat=4, forgotten=1,
                            stopped=1, invalidated=1, replayed=1).items():
        require(meter[key] == wanted, "control count")
    return dict(messages=link.accounting(), counts=meter)


async def study(smoke=False):
    start = now(), cpu()
    panels, prep = {}, {}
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
                source = Reference(4096 if smoke else 1048576, 722930+b)
                groups = {kind: [oracle(source, t, approved=True) for t in tasks(b, kind)]
                          for kind in KINDS}
                prep["source_"+str(b)] = delta(phase)
                for kind in KINDS:
                    rows = groups[kind]
                    if smoke:
                        rows = [rows[i] for i in (0, 6, 12, 18)]
                    for delay in ((0,) if smoke else (0, 12)):
                        arm = panels[f"{kind}_{delay}_{b}"] = {}
                        for method in shuffle(kind, delay, b):
                            arm[method] = await trial(pool, path, owner, source, method, delay, rows)
                            require(frozen == state(host), "model changed")
            phase = now(), cpu()
            audit = controls(pool, path, owner, source, rows[0])
            require(sum(host.withdraw(k) for k in owner.sources[1:]+[owner.source]) == 6 and
                    not host._store._read()[2].any() and not any(row[-1] for row in owner.endpoint.ledger()),
                    "grant withdrawal")
            prep["withdraw"] = delta(phase)
            phase = now(), cpu()
        prep["stop"] = delta(phase)
    prep["total"] = delta(start)
    measured = sum(len(g)*len(rows) for g in panels.values())
    return dict(measured=measured, runners=measured+6, panel=panels, stages=prep, teacher=learned,
                sdk=version("openai-agents"), pydantic=version("pydantic"), withdrawn=7,
                control=audit, proof=None if smoke else exact())


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study()), separators=(",", ":")))
