"""Compare selector policies without changing any consumer-side operation."""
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
from ..amortize.study import Reference, teach, frames
from ..consume.engine import catalog, run
from ..consume.learn import Author
from ..consume.local import Approval
from ..crossover.study import collect, tasks
from ..lookup.index import oracle
from ..lookup.wire import Address
from ..timing.measure import delta
from ..trial import offline, state
from ..resident.link import Session, Hint, open_host as existing
from ..resident.study import controls
from .check import audit
from .inbox import Delivery
from .ledger import learning


MODES = tuple(m+t for m in "GZRQKSB" for t in "ID")


KINDS = ("common", "separate")


def order(batch, kind, delay):
    return Random(542970+batch*1000+KINDS.index(kind)*100+delay).sample(MODES, len(MODES))


def open_host(pool, path, owner, source, code):
    mode, lag = code
    link = existing(pool, path, owner, source, "G" if mode == "G" else "Q")
    if mode != "G":
        inbox = Delivery(mode, lag == "D", lambda: link.site.ticket)
        link.site.policy.rule = inbox
        inbox.epoch(1)
    return link


async def trial(pool, path, owner, source, code, delay, rows, tools, child):
    mode, lag = code
    learned = mode != "G"
    start = now(), cpu()
    child.begin("G" if not learned else "Q", delay, owner)
    try:
        link = open_host(pool, path, owner, source, code)
        remote = Hint(link, child, mode, delay)
        latency, previous = [], 1
        exposure = "R"
        try:
            for i, row in enumerate(rows):
                if row.key.version != previous:
                    previous = row.key.version
                    remote.epoch(previous)
                    if learned:
                        link.site.policy.rule.epoch(previous)
                latency.append(await run(remote, Address, exposure, tools[previous], row, 0, owner))
                remote.reconcile(latency[-1], terminal=True, approved=learning(i))
        finally:
            try:
                meter = link.call("close")
            finally:
                remote.release()
    finally:
        counts, times, ipc = child.end()
    statuses = [z[-1][5] for z in remote.logs]
    stats = remote.summary(counts)
    n = len(rows)
    require(meter["accepted"] == remote.calls == counts["served"] == counts["claimed"] == n
            and not counts.get("declined") and not counts.get("repeat"), "service mismatch")
    history, signals = link.canonical() if learned else (None, [0]*5)
    delivery = link.details() if learned else []
    events = {}
    if learned:
        events = audit(history, statuses, code)
        events.update(link.site.policy.rule.counts)
    paid = delta(start)
    spec = meter.get("spec", 0)
    correct, wrong = meter.get("right", 0), meter.get("wrong", 0)
    taken = stats.get("taken", {}).get("count", 0)
    require(spec == counts.get("tables", 0) == correct+wrong and
            sum(stats.get(k, {}).get("count", 0) for k in ("taken", "wrong", "late", "busy")) == spec and
            taken <= correct and stats.get("wrong", {}).get("count", 0) <= wrong and
            sum(stat["count"] for stat in stats.values()) == n, "unaccounted forecasts")
    if learned:
        approvals = sum(learning(i) for i in range(n))
        require(delivery[0] == n and delivery[1] == meter["confirmed"] == approvals and
                events["immediate"]+events["delayed"] == approvals and not events["purged"] and
                events["delayed"] == (n//12)*int(lag == "D") and
                not signals[1] and counts.get("direct", 0) == n-taken, "bad training")
    else:
        require(counts["direct"] == n, "missing direct calls")
    require(meter.get("reads", 0) == 0 and
            counts.get("vectors", 0) <= spec <= n, "request budget")
    work = [correct, wrong, meter.get("abstain", 0), meter.get("spec_ns", 0),
            getattr(link, "missed", 0)+meter.get("late", 0)]
    return [[paid["wall"], paid["cpu"], sum(latency)], frames(link), delivery, work,
            counts, times, ipc, stats, events], history


def withdraw_gate(pool, path, owner, source, child, mode):
    child.begin("Q", 65)
    link = open_host(pool, path, owner, source, mode+"D")
    remote = Hint(link, child, mode, 65)
    gate = link.site.policy.rule
    try:
        for i, task in enumerate(list(tasks(0, "common"))[:11]):
            row = oracle(source, task, approved=True)
            ticket = Approval(str(i), row.key.site, 1, True, True, now()+10**10)
            remote.submit("issue", ticket).result(10)
            remote.submit("propose", ticket, row.context, None)
            remote.proposal.result(10)
            if i == 9:
                require(len(gate.queue) == 1 and len(link.site.policy.units) == 9 and
                        link.original[-1][1] == row.key.method, "missing common prediction")
                remote.withdraw("8")
                require(not link.site.policy.units and now() < remote.due, "late cancellation")
            if i >= 9:
                require(not gate.queue and gate.book.locked and not gate.book.credits and
                        not gate.basis and not gate.halt, "retained evidence")
            if i == 10:
                require(link.original[-1][1] is None, "unapproved update")
            stamp = now()
            served = remote.submit("demand", ticket, row.context, row.key, 1, row.points, stamp)
            require(served.result(10) == row.expected, "wrong service")
            remote.reconcile(now()-stamp, terminal=i != 10, approved=i != 9)
        meter = link.call("close")
        require(remote.logs[9][-1][5] in ("invalid", "busy") and
                remote.logs[10][-1][5] == "missing", "retained or replayed")
    finally:
        remote.release()
        counts, _, _ = child.end()
    stats = remote.summary(counts)
    require(meter["confirmed"] == 9 and meter["omitted"] == 2 and meter["cleared"] == 1
            and counts["claimed"] == counts["served"] == 11 and gate.counts["purged"] == 1, "receipts")
    return dict(status=list(link.accepted), released=gate.counts,
                cases={k: s["count"] for k, s in stats.items()}, counts=counts)


def audit_gates(pool, path, owner):
    child = Session(path.parent, 4096, 0, "common", True)
    try:
        source = Reference(4096, 180320)
        result = {m: withdraw_gate(pool, path, owner, source, child, m) for m in "SB"}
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
                        rows = rows[:12]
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
                                require(history == records.setdefault(mode, history),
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
            gates = audit_gates(pool, path, owner)
            checked = controls(pool, path, owner)
            checked["gates"] = gates
            require(sum(host.withdraw(k) for k in owner.sources[1:]+[owner.source]) == 6 and
                    not host._store._read()[2].any() and not any(row[-1] for row in owner.endpoint.ledger()),
                    "incomplete withdrawal")
            prep["withdraw"] = delta(phase)
            phase = now(), cpu()
        prep["stop"] = delta(phase)
    prep["total"] = delta(start)
    return dict(delay=delay, measured=measured, runners=measured+6, panel=panels, stages=prep,
                teacher=learned, sdk=version("openai-agents"), withdrawn=7, control=checked)


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study()), separators=(",", ":")))
