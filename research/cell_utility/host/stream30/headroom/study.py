"""Current-time, nominal and independent-consumer admission on identical approved facts."""
import asyncio
from dataclasses import replace
import sys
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
from ..resident.link import open_host as existing
from ..redemption.study import Hint
from ..resident.study import controls
from ..credit.ledger import learning
from ..probes.study import audit_gates
from .admission import RULES, Clocked, Window
from .check import audit
from .session import Session


MODES = tuple(m+str(t) for t in range(6) for m in RULES)


KINDS = ("common", "separate")


def order(batch, kind):
    return Random(612091+batch*1000+KINDS.index(kind)*100).sample(MODES, len(MODES))


class Mixed(Hint):
    def __init__(self, link, child, path, window):
        super().__init__(link, child, "G" if path == "G" else "Q", 0)
        self.window = window
        self.schedule = True

    def submit(self, op, *args):
        if op != "issue":
            return super().submit(op, *args)
        require(self.active is None, "outstanding call")
        self.active, = args
        self.early = self.receipt = self.started = self.proposal = self.checked = None
        self.permit(self.active)
        start, self.due = self.child.call("arm", vars(self.active))
        self.window.attach(self.active, start, self.due, schedule=self.schedule)
        return self.inner.submit(op, *args)

    def withdraw(self, unit):
        self.window.remove()
        super().withdraw(unit)


def open_host(pool, path, owner, source, code, window):
    mode = code[0]
    link = existing(pool, path, owner, source, "G" if mode == "G" else "Q")
    if mode != "G":
        inbox = Clocked(mode, lambda: link.site.ticket, window)
        link.site.policy.rule = inbox
        inbox.epoch(1)
    return link


async def trial(pool, path, owner, source, code, schedule, rows, tools, child):
    mode = code[0]
    learned = mode != "G"
    start = now(), cpu()
    child.begin(RULES[mode], schedule, owner)
    try:
        window = Window(mode)
        link = open_host(pool, path, owner, source, code, window)
        remote = Mixed(link, child, mode, window)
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
    statuses = [item[-1][5] for item in remote.logs]
    proofs = counts.pop("proofs")
    stats = remote.summary(counts)
    n = len(rows)
    require(meter["accepted"] == remote.calls == counts["served"] == counts["claimed"] == n
            and not counts.get("declined") and not counts.get("repeat"), "service mismatch")
    history, signals = link.canonical() if learned else (None, [0]*5)
    delivery = link.details() if learned else []
    events = audit(history, statuses, proofs, code, window.rows)
    require(sum(p[0] for p in proofs) == counts.get("vectors", 0), "scan count")
    if learned:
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
                events["delayed"] == n//12 and events["staged"] == approvals and
                events["accepted_used"] == events["redeemed"] and not events["removed"] and
                not signals[1] and counts.get("direct", 0) == n-taken, "bad training")
    else:
        require(counts["direct"] == n, "missing direct calls")
    require(meter.get("reads", 0) == 0 and
            counts.get("vectors", 0) <= spec <= n, "request budget")
    work = [correct, wrong, meter.get("abstain", 0), meter.get("spec_ns", 0),
            getattr(link, "missed", 0)+meter.get("late", 0)]
    return [[paid["wall"], paid["cpu"], sum(latency)], frames(link), delivery, work,
            counts, times, ipc, stats, events], history


def denied(pool, path, owner):
    # No deadline permission, authorization revoked, wrong ticket, then a pending withdrawal.
    child = Session(path.parent, 4096, 0, "common", True)
    try:
        source = Reference(4096, 180320)
        child.begin("P", 99)
        window = Window("H")
        link = open_host(pool, path, owner, source, "H", window)
        remote = Mixed(link, child, "H", window)
        inbox = link.site.policy.rule
        try:
            for i, task in enumerate(list(tasks(0, "common"))[:11]):
                row = oracle(source, task, approved=True)
                ticket = Approval(str(i), row.key.site, 1, True, True, now()+10**10)
                remote.schedule = i != 6
                remote.submit("issue", ticket).result(10)
                if i == 7:
                    window.remove()
                if i == 8:
                    window.grant = replace(ticket, unit="other")
                remote.submit("propose", ticket, row.context, None)
                remote.proposal.result(10)
                if i in (6, 7, 8):
                    require(link.original[-1][1] is None and window.rows[-1][3] is None
                            and inbox.book.left == 2, "unlicensed scheduling")
                if i == 9:
                    require(window.rows[-1][4] is True and inbox.book.left == 1 and
                            len(inbox.queue) == 1, "not admitted")
                    remote.withdraw("8")
                    require(now() < remote.due and inbox.book.locked and not inbox.queue
                            and not window.grant, "cancellation")
                if i == 10:
                    require(link.original[-1][1] is None and not inbox.book.left,
                            "unapproved replacement")
                stamp = now()
                served = remote.submit("demand", ticket, row.context, row.key, 1, row.points, stamp)
                require(served.result(10) == row.expected, "ordinary result")
                remote.reconcile(now()-stamp, terminal=i != 10, approved=i != 9)
            meter = link.call("close")
        finally:
            remote.release()
            counts, _, _ = child.end()
        counts.pop("proofs")
        summary = remote.summary(counts)
        require(counts["tables"] == 1 and counts["direct"] == counts["claimed"] == 11 and
                meter["confirmed"] == 9 and meter["omitted"] == 2 and meter["cleared"] == 1
                and inbox.counts["removed"] == inbox.counts["purged"] == 1,
                "wrong scope or approval counts")
        return dict(suppressed=3, released=inbox.counts, counts=counts,
                    cases={k: s["count"] for k, s in summary.items()})
    finally:
        child.close()


async def study(kind, smoke=False):
    require(kind in KINDS, 'panel')
    delay = [3, 5, 12]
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
                phase = now(), cpu()
                rows = [oracle(source, t, approved=True) for t in tasks(b, kind)]
                prep["oracle_"+kind+str(b)] = delta(phase)
                if smoke:
                    rows = rows[:12]
                initial = order(b, kind)
                if smoke:
                    initial = [c for c in initial if c[1] in "05"]
                records, arms = {}, []
                before = collect()
                phase = now(), cpu()
                child = Session(path.parent, source.n, b, kind, True)
                opened = delta(phase)
                try:
                    for mode in initial+initial[::-1]:
                        result, history = await trial(pool, path, owner, source, mode,
                                                      int(mode[1:]), rows, tools, child)
                        if history is not None:
                            if mode[0] == "Z":
                                require(history == records.setdefault(mode, history),
                                        "unexpected change of method")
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
                after = collect()
                panels[f"{kind}_{b}"] = [initial, before, after, arms,
                                         [opened, stopped, usage, traffic]]
            phase = now(), cpu()
            gates = audit_gates(pool, path, owner)
            gates["scheduling"] = denied(pool, path, owner)
            checked = controls(pool, path, owner)
            checked["gates"] = gates
            require(sum(host.withdraw(k) for k in owner.sources[1:]+[owner.source]) == 6 and
                    not host._store._read()[2].any() and not any(row[-1] for row in owner.endpoint.ledger()),
                    "incomplete withdrawal")
            prep["withdraw"] = delta(phase)
            phase = now(), cpu()
        prep["stop"] = delta(phase)
    prep["total"] = delta(start)
    return dict(delay=delay, group=kind, measured=measured, runners=measured+6, panel=panels, stages=prep,
                teacher=learned, sdk=version("openai-agents"), withdrawn=7, control=checked)


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study(sys.argv[1])), separators=(",", ":")))
