"""All actual crossings are metered, including every byte of the independent raw transcript."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import perf_counter_ns as now, process_time_ns as cpu

from host import LEARN, SHADOW
from host.native_cell.exercise import offline
from host.native_cell.utility.replay import enroll, score
from prefix import DOMAINS
from stream_owner import require
from ..allocation.policy import RULES
from ..allocation.run import project_panel
from ..drift.panel import TEACHERS
from ..insertion.model import rows
from ..insertion.run import Bank
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY)
from ..frames.codec import take
from ..ordered.codec import CASES
from ..ranking.run import Gate, Link as Route
from ..solo.verifier import VERIFIED, WITHDRAW
from .codec import ARMS, RESET, RETIRE, STOP, begin, grant_packet, hello, policy, summary


@contextmanager
def client(module, *args):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+"."+module, *args],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield child
        finally:
            if child.poll() is None:
                child.stdin.close()
                child.wait(timeout=30)


def child_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(1e9*(usage.ru_utime+usage.ru_stime))


class Link(Route):
    def __init__(self, arm, case, scope, stack):
        reviewers = {k: stack.enter_context(client("verifier")) for k in ("minimal", "full")}
        super().__init__(arm, case, stack.enter_context(client("reader", case)), reviewers)
        self.arm, self.scope, self.lane = arm, scope, begin(scope)
        self.choice = policy(case, arm)
        self.cpu = Counter()

    def pipe(self, method, suffix, wire):
        verifier = self.reviewers[method]
        tick = now()
        verifier.stdin.write(wire)
        verifier.stdin.flush()
        require(take(verifier.stdout, 1) == VERIFIED, "audit failure")
        self.account(method+suffix, tick, len(wire), 1)

    def attach(self, domain, config):
        label = hello(domain, self.case, self.arm, self.scope)
        self.control("attach", b"I"+label+config)
        for method in self.reviewers:
            self.pipe(method, "_attach", hello(domain, self.case, self.arm, self.scope, method == "full"))

    def enroll(self, owner):
        if self.arm in RULES:
            return
        if self.grant is None:
            self.grant = enroll(owner, LEARN)
            scope = self.scope if self.arm == "R" else self.lane
            self.control("grant", grant_packet(self.grant, scope))
        else:
            require(self.arm == "R" and self.scope == 3, "unapproved reuse")

    def review(self, op, count, raw=b"", reply=b""):
        if op == WITHDRAW:
            self.checkpoint(RETIRE, "_retire")
            return
        require(op == 0 and len(self.trace) == 2, "one activation")
        self.pipe("minimal", "", summary(self.arm, count, self.prepared[0], self.flag)+reply)
        self.pipe("full", "", bytes(self.trace)+raw+reply)

    def checkpoint(self, tag, suffix):
        for method in self.reviewers:
            self.pipe(method, suffix, tag+bytes([self.lane, self.choice.n]))

    def snapshot(self):
        require(not self.missing and not self.trace, "unacknowledged")
        self.close_segment()
        return dict(learned=self.choice.learned, states=dict(self.conditions), costs=dict(self.costs))

    def reset(self, owner):
        self.control("reset", b"Y"+bytes([self.lane+1, self.choice.n]))
        self.checkpoint(RESET, "_reset")
        self.lane += 1
        self.choice = policy(self.case, self.arm)
        self.conditions.clear()
        self.costs.clear()
        self.last = self.prepared = None
        self.enroll(owner)
        self.control("no_previous", b"T", DENY)

    def stop(self):
        self.control("denied", b"T", DENY)
        self.control("close", b"Z")
        self.checkpoint(STOP, "_close")
        for key, child in (("reader", self.child), *self.reviewers.items()):
            start = child_cpu()
            require(child.wait(timeout=30) == 0, "child status")
            self.cpu[key+"_cpu_ns"] += child_cpu()-start


class Fan:
    def __init__(self, stack, domain, case, scope):
        self.domain = domain
        self.links = {k: Link(k, case, scope, stack) for k in ARMS}

    def check(self, phase, message):
        require(phase == "attach/L" and message[:1] == b"I", "partition")
        for link in self.links.values():
            link.attach(self.domain, message[1:])


async def consume(bank, links, feed):
    owner = bank.owner
    fees = Counter()
    for i, key in enumerate(sorted(feed, key=lambda z: (z[1], z[0]))):
        if i == len(feed)//2:
            expired = links["X"].grant
            links["X"].withdraw(owner)
        masks = {k: link.choice.mask() for k, link in links.items()}
        gate = Gate(bank, links, masks)
        t = now()
        for window in feed[key]:
            await score(owner, bank.shadow, gate, window)
        fees["sdk_ns"] += now()-t
        observed = tuple(gate.observed)
        require(observed and feed[key] == observed and not gate.intent, "incomplete")
        require(gate.chosen == [(s, RULES["P"] >> s & 1) for s, _ in rows(observed)], "action")
        symbols = [v for _, v in rows(observed)]
        fees.update(steps=len(symbols), trials=1, windows=len(observed))
        for k in ARMS[::1 if i % 2 else -1]:
            link = links[k]
            with owner.host._transaction():
                owner._authorize(bank.shadow, SHADOW)
                if link.grant is not None:
                    owner._authorize(link.grant, LEARN)
            link.prove(i+1, masks[k], observed, symbols)
    with owner.host._transaction():
        try:
            owner._authorize(expired, LEARN)
        except PermissionError:
            pass
        else:
            raise ValueError("withdrawn grant")
    return dict(usage=fees, routes={k: link.snapshot() for k, link in links.items()})


def ledger():
    return dict(services={}, traffic={k: defaultdict(Counter) for k in ARMS}, clocks=Counter())


async def experiment(domain, worker, feed, result, case, scope):
    start, cpu_start = now(), cpu()
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        fan = Fan(stack, domain, case, scope)
        bank = Bank("L", tmp, domain, worker, fan, stack)
        links, owner = fan.links, bank.owner
        for link in links.values():
            link.enroll(owner)
        indexes = list(range(3)) if scope == 3 else [scope]
        for i, index in enumerate(indexes):
            if i:
                for link in links.values():
                    link.reset(owner)
            name = TEACHERS[index]
            result["services"][domain+"_"+name] = await consume(bank, links, feed[name])
        for link in links.values():
            link.control("outside_scope", b"Y"+bytes([link.lane+1, link.choice.n]), DENY)
        require(owner.revoke(links["R"].grant[2]) == 1, "scope end")
        links["R"].control("expired_final", b"T", DENY)
        require(owner.revoke(bank.shadow[2]) == 1, "end consumption")
        for k, link in links.items():
            link.stop()
            result["clocks"].update(link.cpu)
            for key, amount in link.legs.items():
                result["traffic"][k][key].update(amount)
        require(not owner.work, "unexpected training")
    result["clocks"].update(service_ns=now()-start, host_cpu_ns=cpu()-cpu_start, sessions=1)


def run(worker, archive):
    require(version("openai-agents") == "0.28.0" and len(TEACHERS) == 3, "environment")
    start = now()
    runs = {case+"_"+scope: ledger() for case in CASES for scope in ("one", "group")}
    for i, domain in enumerate(DOMAINS):
        feed, _ = project_panel(archive, domain, False)
        for label in list(runs)[::1 if i == 0 else -1]:
            case, mode = label.split("_")
            for scope in ([3] if mode == "group" else range(3)):
                with offline():
                    awaitable = experiment(domain, worker, feed, runs[label], case, scope)
                    asyncio.run(awaitable)
    return dict(elapsed_ns=now()-start, runs=runs)


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), separators=(",", ":"), sort_keys=True))
