"""Hard wire ceiling. All data and all public control traffic go through the same meter."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from copy import copy
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import perf_counter_ns as now, process_time_ns as cpu

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import offline
from host.native_cell.utility.replay import enroll
from prefix import DOMAINS, encoded
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, OK, Metered, current, get, permit, put)
from ..frames.codec import grants
from ..inventory.codec import PURPOSE, ROUNDS, SERIAL, catalog, symbols
from ..inventory.run import child_cpu
from ..inventory.service import observe, panel
from .policy import ARMS, CASES, one_step, policy, teardown
from .proof import receipt, verify


@contextmanager
def client(role):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".endpoint", role],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.stdin.close()
                process.wait(timeout=30)


class Link:
    def __init__(self, owner, config, stack, arm, case):
        start, before = now(), cpu()
        self.mode, self.maximum, self.retry_all = case
        self.state = policy(config["domain"], arm)
        self.owner, self.shadow = owner, config["shadow"]
        self.registered = arm in "SHX"
        self.grant = enroll(owner, LEARN) if self.registered else None
        info = dict(config, arm=arm, mode=self.mode, retry=int(self.retry_all))
        head = b"I"+encoded(info)
        required = 2*(len(head)+9+107*int(self.registered))+teardown(self.registered)
        require(self.maximum >= required, "not enough even to open")
        self.fixed = required
        self.active, self.short = True, 0
        self.total = 0
        self.traffic = defaultdict(lambda: [0, 0, 0])
        self.fees, self.stages, self.stats = [], Counter(), Counter()
        self.peers = {}
        for role in ("receiver", "review"):
            self.peers[role] = stack.enter_context(client(role))
            self.rpc(role, head)
            if self.grant:
                self.rpc(role, b"G"+bytes([1])+grants(self.grant))
        require(required == self.total+teardown(self.registered), "startup mismatch")
        self.times = Counter(open=now()-start, host=cpu()-before)

    def rpc(self, role, data, expected=OK, width=1, duplicate=False):
        reader = self.peers[role]
        k = "R" if duplicate else chr(data[0])
        require(self.total+8+len(data)+width <= self.maximum, "insufficient funds")
        put(reader.stdin, data)
        reply = get(reader.stdout)
        require(len(reply) == width and (expected is None or expected == reply), "status")
        self.total += 8+len(data)+len(reply)
        row = self.traffic[k]
        row[0] += 1
        row[1] += 4+len(data)
        row[2] += 4+len(reply)
        return reply

    def retire(self):
        start, before, old = now(), cpu(), self.total
        require(self.grant and self.owner.revoke(self.grant[2]) == 1, "withdrawal")
        for role in self.peers:
            self.rpc(role, b"T", DENY)
            self.rpc(role, b"W")
        require(self.total-old == 40, "withdrawal fee")
        self.state.retire()
        self.grant = None
        self.times.update(retire=now()-start, host=cpu()-before)

    def attempt(self, stage, xs):
        require(self.active, "finished")
        if stage == "repeat" and self.state.arm == "X" and self.grant:
            self.retire()
        start, before, old = now(), cpu(), self.total
        with self.owner.host._transaction():
            current(self.owner, self.shadow)
            if self.grant:
                self.owner._authorize(self.grant, LEARN)
        # A failed quote must not move either the live cursor or its history.
        s = copy(self.state)
        boundary = s.phase != ROUNDS.index(stage)
        if boundary:
            s.advance()
        require(s.phase == ROUNDS.index(stage), "wrong stage")
        wire, candidate = s.request(xs)
        retry = not s.n or self.retry_all
        width = len(receipt(self.mode, xs, s.m, s.n+1, retry))
        due = one_step(len(wire), width, retry, boundary)
        amount = old+due+teardown(self.grant is not None)
        self.times.update(quote=now()-start)
        if amount > self.maximum:
            self.active, self.short = False, amount-self.maximum
            self.times.update(failed_quote=now()-start, host=cpu()-before)
            return
        tick = now()
        if boundary:
            for role in self.peers:
                self.rpc(role, b"B"+bytes([self.state.phase])+SERIAL.pack(s.n))
        if retry:
            self.rpc("receiver", b"D"+wire, None, width)  # consumed by the transport, dropped for the application
        reply = self.rpc("receiver", b"D"+wire, None, width, retry)
        verify(self.mode, reply, xs, s.m, s.n+1, retry)
        agreed = OK+SERIAL.pack(s.updates+int(s.flag() == 0))
        self.rpc("review", b"V"+wire+reply, agreed, 3)
        self.rpc("receiver", b"C"+SERIAL.pack(s.n+1), agreed, 3)
        require(self.total-old == due, "estimate mismatch")
        self.stats.update({f"flag{s.flag()}": 1, "order_bytes": width, "request_bytes": len(wire)})
        s.commit(candidate)
        self.state = s
        self.fees.append(due)
        self.stages[stage] += 1
        self.times.update(deliver=now()-tick, host=cpu()-before)

    def close(self):
        start, before = now(), cpu()
        for role, reader in self.peers.items():
            self.rpc(role, b"T", DENY)
            child_start = child_cpu()
            self.rpc(role, b"Z")
            require(reader.wait(timeout=30) == 0, "worker close")
            self.times[role] += child_cpu()-child_start
        self.times.update(close=now()-start, host=cpu()-before)
        require(self.state.n == len(self.fees) and self.total == self.fixed+sum(self.fees)
                and self.maximum >= self.total and self.grant is None, "closure")
        return dict(stages=self.stages, fixed=self.fixed, used=self.total, short=self.short,
                    wire=dict(self.traffic), ns=self.times, stats=self.stats)


async def experiment(domain, worker, data, case):
    origin, begin = now(), cpu()
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        path = Path(tmp)/"L"
        host = Controller(path, domain, create=True)
        stack.callback(host.close)
        owner = Metered(Endpoint(host, catalog(domain)), worker)
        shadow = enroll(owner, SHADOW)
        permit(owner, shadow, True)
        config = dict(worker=str(owner.worker), path=str(path), domain=domain, shadow=shadow,
                      purpose=PURPOSE, approve=True)
        links = {a: Link(owner, config, stack, a, case) for a in ARMS}
        sdk = Counter()
        for stage in ROUNDS:
            for windows in data[stage]:
                if not any(link.active for link in links.values()):
                    break
                started = now()
                observed = []
                for groups in windows:
                    with owner.host._transaction():
                        current(owner, shadow)
                    observed.append(await observe(owner, shadow, groups))
                require(windows == tuple(observed), "wrong window")
                xs = symbols(observed, len(catalog(domain)))
                sdk.update(trials=1, windows=len(observed), elapsed_ns=now()-started)
                for a in ARMS[::1 if sdk["trials"] % 2 else -1]:
                    if links[a].active:
                        links[a].attempt(stage, xs)
                del xs, observed
        for link in links.values():
            if link.grant:
                link.retire()
        require(not owner.work and owner.revoke(shadow[2]) == 1, "shutdown")
        routes = {a: link.close() for a, link in links.items()}
        series = {a: link.fees for a, link in links.items()}
    return dict(sdk=sdk, routes=routes, host_ns=cpu()-begin, wall_ns=now()-origin), series


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    tick, before = now(), cpu()
    result = {}
    for d, domain in enumerate(DOMAINS):
        data, logs = panel(archive, domain)
        runs, fees, pairs = {}, {}, {}
        for case in CASES[::1 if d == 0 else -1]:
            mode, budget, retry = case
            label = mode+str(budget)+("R" if retry else "")
            with offline():
                runs[label], fees[label] = asyncio.run(experiment(domain, worker, data, case))
        for arm in ARMS:
            c, f = (fees[key][arm] for key in ("C16384", "F16384"))
            n = min(len(c), len(f))
            for key in ("C4096", "C8192"):
                shorter = fees[key][arm]
                require(c[:len(shorter)] == shorter, "unchanged accepted prefix")
            pairs[arm] = [n, sum(c[:n]), sum(f[:n])]
        result[domain] = dict(cases=runs, paired=pairs, screen=logs)
    return dict(runs=result, total_ns=now()-tick, host_ns=cpu()-before, children_ns=child_cpu())


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
