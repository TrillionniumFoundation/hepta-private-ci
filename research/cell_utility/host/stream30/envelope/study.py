"""Same script and live authorization for all three handoff timings. No external model."""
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
from ..amortize.local import connect
from ..amortize.study import Reference, teach, frames
from ..consume.engine import catalog, run
from ..consume.learn import Author
from ..consume.local import Approval
from ..lookup.index import oracle
from ..lookup.wire import Address
from ..shift.study import KINDS, tasks
from ..timing.measure import delta
from ..trial import offline, state
from .channel import client


MODES = ["G", "I", "V"]+[m+p for m in "HQR" for p in "SAM"]


def order(kind, delay, b):
    return Random(729101+600*KINDS.index(kind)+31*delay+b).sample(MODES, len(MODES))


async def trial(pool, path, owner, source, mode, delay, rows, tools):
    measured = len(mode) == 2
    start = now(), cpu()
    link = (client(pool, path, owner, source, mode) if measured else
            connect(pool, path, owner, source, mode, 6))
    loaded = delta(start)
    active = "C" if mode[0] in "VH" else ("R" if measured else mode)
    latency, last = [], 1
    try:
        for row in rows:
            if last != row.key.version:
                last = row.key.version
                link.call("epoch", last)
            latency.append(await run(link, Address, active, tools[last], row, delay, owner))
            if measured:
                link.finish(terminal=True, approved=True)
    finally:
        meter = link.call("close")
    cost = delta(start)
    items = len(rows)
    proof = link.details() if measured else [0]*8
    require(meter["accepted"] == items and meter.get("confirmed", 0) == proof[0] == proof[1]
            == (items if measured else 0), "not all acknowledged")
    require(meter["reads"] == items+meter.get("wrong", 0) and
            meter.get("spec", 0) == meter.get("taken", 0)+meter.get("unused", 0), "bad scan count")
    total = frames(link)
    counts = [meter.get(k, 0) for k in ("right", "wrong", "abstain", "taken", "early",
                                       "unused", "direct", "reads")]
    counts.append(getattr(link, "missed", 0)+meter.get("late", 0))
    bucket = link.accounting()
    if measured:
        require(total[0] == 3+3*items-proof[2] and
                bucket.get("confirm", [0])[0]+bucket.get("carry", [0])[0] == items,
                "incorrect traffic")
    data = [[cost["wall"], cost["cpu"], sum(latency), sum(latency[18:]),
             loaded["wall"], loaded["cpu"]], total, proof, counts,
            bucket.get("confirm", [0]*4), bucket.get("carry", [0]*4)]
    return data, link.receiver.trace if measured else None


def controls(pool, path, owner, source, row):
    links = {code: client(pool, path, owner, source, "H"+code) for code in "SAM"}

    def start(wire, number):
        ticket = Approval(str(number), row.key.site, 1, True, True, now()+10**10)
        wire.call("issue", ticket)
        wire.call("propose", ticket, row.context, None)
        return ticket, row.context, row.key, 1, row.points, now()

    def demand(wire, args):
        require(wire.call("demand", *args) == row.expected, "wrong service result")

    pending, reports, signs = {}, {}, []
    for code, wire in links.items():
        demand(wire, start(wire, 1))
        wire.finish(terminal=True, approved=True)
        wire.withdraw("1")
        site = wire.receiver.site
        signs.append([site.snapshot()])
        demand(wire, start(wire, 2))
        wire.finish(terminal=True, approved=False)
        wire.flush()
        signs[-1].append(site.snapshot())
        demand(wire, start(wire, 3))
        wire.finish(terminal=True, approved=True)
        args = start(wire, 4)
        wire.flush()
        require(site.cache and len(site.policy.units) == 1, "missing active state")
        signs[-1].append(site.snapshot())
        wire.withdraw("3")
        require(not site.cache and not site.policy.units, "stale ordinary state")
        signs[-1].append(site.snapshot())
        demand(wire, args)
        wire.finish(terminal=False, approved=True)
        wire.flush()
        pending[code] = start(wire, 5)
    require(signs[0] == signs[1] == signs[2], "different evidence after cancellation")
    require(owner.endpoint.host.withdraw(owner.sources[0]) == 1, "prior withdrawal")
    for code, wire in links.items():
        args = pending[code]
        demand(wire, args)
        demand(wire, args)
        wire.finish(terminal=True, approved=True)
        wire.call("revoke")
        try:
            demand(wire, args)
        except PermissionError:
            pass
        else:
            raise AssertionError("revoked service")
        meter = wire.call("close")
        expected = dict(accepted=5, replayed=1, cleared=2, omitted=3, confirmed=2-int(code == "M"),
                        direct=2, invalidated=1, removed=1, unused=2)
        require(all(meter[k] == n for k, n in expected.items()), "control ledger")
        require(wire.dropped == int(code == "M"), "wrong cancellation")
        reports[code] = dict(counts=meter, messages=frames(wire), delivery=wire.details())
    return reports


async def study(smoke=False):
    start = now(), cpu()
    panels, prep = {}, {}
    matches = 0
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
                phase = now(), cpu()
                tools = {v: catalog(6, v) for v in (1, 2)}
                prep["tools_"+str(b)] = delta(phase)
                for kind in KINDS:
                    rows = groups[kind]
                    if smoke:
                        rows = [rows[i] for i in (0, 1, 12, 13)]
                    for delay in ((0,) if smoke else (0, 12)):
                        arm = panels[f"{kind}_{delay}_{b}"] = {}
                        records = {}
                        for m in order(kind, delay, b):
                            arm[m], trace = await trial(pool, path, owner, source, m, delay, rows, tools)
                            require(frozen == state(host), "changed prior")
                            if trace is not None:
                                require(len(trace) == 2*len(rows)+2, "incomplete trace")
                                previous = records.setdefault(m[0], trace)
                                require(previous == trace, "different approval history or action")
                                matches += len(rows)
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
    return dict(measured=measured, runners=measured+6, same_history_members=matches, panel=panels,
                stages=prep, teacher=learned, sdk=version("openai-agents"), withdrawn=7, control=audit)


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study()), separators=(",", ":")))
