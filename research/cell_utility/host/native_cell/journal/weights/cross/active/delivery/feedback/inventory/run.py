"""Bounded local pipes, identical observed SDK service and full receiver proof for all controls."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
from pathlib import Path
import resource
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
from .codec import ARMS, HEAD, PURPOSE, ROUNDS, SERIAL, State, catalog, check_report, symbols
from .prices import budgets
from .service import observe, panel


def child_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(1e9*(usage.ru_utime+usage.ru_stime))


@contextmanager
def client(role):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".endpoint", role],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield child
        finally:
            if child.poll() is None:
                child.stdin.close()
                child.wait(timeout=30)


class Link:
    def __init__(self, config, arm, owner, stack):
        tick, start = now(), cpu()
        self.state = State(config["domain"], arm)
        self.arm, self.owner, self.shadow = arm, owner, config["shadow"]
        self.traffic = defaultdict(lambda: [0, 0, 0, 0])
        self.stats = Counter()
        self.clocks = Counter()
        self.fees, self.fixed, self.total = [], 0, 0
        self.peers = {}
        self.grant = enroll(owner, LEARN) if arm in "SHX" else None
        for role in ("receiver", "review"):
            self.peers[role] = stack.enter_context(client(role))
            self.rpc("setup", role, b"I"+encoded(dict(config, arm=arm)))
            if self.grant:
                self.rpc("probe_grant", role, b"G"+bytes([0])+grants(self.grant), DENY)
                self.rpc("grant", role, b"G"+bytes([1])+grants(self.grant))
        self.fixed += self.total
        self.clocks.update(open_ns=now()-tick, host_cpu_ns=cpu()-start)

    def rpc(self, key, role, data, expected=OK):
        reader = self.peers[role]
        t = now()
        put(reader.stdin, data)
        reply = get(reader.stdout)
        row = self.traffic[key+"_"+role]
        row[0] += 1
        row[1] += len(data)+4
        row[2] += len(reply)+4
        row[3] += now()-t
        if not key.startswith("probe"):
            self.total += len(data)+len(reply)+8
        require(expected is None or reply == expected, "unexpected endpoint status")
        return reply

    def confirm(self, xs, request, key, retry):
        answer = self.rpc(key, "receiver", b"D"+request, None)
        check_report(answer, xs, self.state.m, self.state.n+1, retry)
        return answer

    def deliver(self, stage, xs):
        s = self.state
        tick, start, before = now(), cpu(), self.total
        with self.owner.host._transaction():
            current(self.owner, self.shadow)
            if self.grant:
                self.owner._authorize(self.grant, LEARN)
        if s.phase != ROUNDS.index(stage):
            require(s.phase+1 == ROUNDS.index(stage), "stage")
            for role in self.peers:
                self.rpc(stage+"_boundary", role, b"B"+bytes([s.phase])+SERIAL.pack(s.n))
            s.advance()
        request, candidate = s.request(xs)
        index, n, length = HEAD.unpack_from(request)
        self.stats[stage+"_payload"] += length
        self.stats[stage+"_flag"+str(s.flag())] += 1
        if not s.n:
            for wrong in (index+4, index ^ 1):
                bad = HEAD.pack(wrong, n, length)+request[HEAD.size:]
                self.rpc("probe_invalid", "receiver", b"D"+bad, DENY)
        first = self.confirm(xs, request, stage+"_data", False)
        second = self.confirm(xs, request, "probe_duplicate" if s.n else "retry", True)
        require(first[2:] == second[2:], "retry inconsistency")
        ack = first if s.n else second
        if not s.n:
            self.rpc("probe_report", "review", b"V"+request+ack[:2]+bytes([ack[2] ^ 1])+ack[3:], DENY)
        progress = OK+SERIAL.pack(s.updates+int(s.flag() == 0))
        self.rpc(stage+"_data", "review", b"V"+request+ack, progress)
        self.rpc(stage+"_confirm", "receiver", b"C"+SERIAL.pack(s.n+1), progress)
        s.commit(candidate)
        self.fees.append(self.total-before)
        self.clocks.update(deliver_ns=now()-tick, host_cpu_ns=cpu()-start)

    def withdraw(self):
        tick, start, before = now(), cpu(), self.total
        require(self.grant and self.owner.revoke(self.grant[2]) == 1, "revoke")
        for role in self.peers:
            self.rpc("probe_expired", role, b"T", DENY)
            self.rpc("retire", role, b"W")
            self.rpc("probe_reuse", role, b"G"+bytes([1])+grants(self.grant), DENY)
        self.grant = None
        self.state.retire()
        self.fixed += self.total-before
        self.clocks.update(retire_ns=now()-tick, host_cpu_ns=cpu()-start)

    def close(self):
        tick, start, before = now(), cpu(), self.total
        for role, reader in self.peers.items():
            self.rpc("probe_closed", role, b"T", DENY)
            child_start = child_cpu()
            self.rpc("close", role, b"Z")
            require(reader.wait(timeout=30) == 0, "endpoint status")
            self.clocks[role+"_cpu_ns"] += child_cpu()-child_start
        self.fixed += self.total-before
        self.clocks.update(close_ns=now()-tick, host_cpu_ns=cpu()-start)
        require(self.state.n == len(self.fees) and self.fixed+sum(self.fees) == self.total, "charge closure")
        return dict(fixed=self.fixed, learned=self.state.updates, clocks=self.clocks, stats=self.stats,
                    legs=dict(self.traffic))


async def experiment(domain, worker, data):
    tick, start = now(), cpu()
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        path = Path(tmp)/"L"
        host = Controller(path, domain, create=True)
        stack.callback(host.close)
        owner = Metered(Endpoint(host, catalog(domain)), worker)
        shadow = enroll(owner, SHADOW)
        permit(owner, shadow, True)
        config = dict(worker=str(owner.worker), path=str(path), domain=domain, shadow=shadow,
                      purpose=PURPOSE, approve=True)
        links = {a: Link(config, a, owner, stack) for a in ARMS}
        stats = {}
        for stage in ROUNDS:
            if stage == "repeat":
                links["X"].withdraw()
            summary = stats[stage] = Counter()
            require(data[stage], "each stage required")
            for windows in data[stage]:
                actual = []
                sdk = now()
                for groups in windows:
                    with owner.host._transaction():
                        current(owner, shadow)
                    actual.append(await observe(owner, shadow, groups))
                require(windows == tuple(actual), "SDK projection")
                xs = symbols(actual, len(catalog(domain)))
                summary.update(sdk_ns=now()-sdk, windows=len(actual), deliveries=1,
                               calls=len(xs)-len(actual), batches=sum(map(len, actual)),
                               parallel=sum(len(g) > 1 for w in actual for g in w))
                for arm in ARMS[::1 if links["H"].state.n % 2 else -1]:
                    links[arm].deliver(stage, xs)
                if stage == "early":
                    require(links["S"].fees[-1] == links["H"].fees[-1], "same early service")
                if stage == "repeat":
                    require(links["E"].fees[-1] == links["X"].fees[-1], "post-retirement fallback")
        for arm in ("S", "H"):
            links[arm].withdraw()
        require(owner.revoke(shadow[2]) == 1 and not owner.work, "shadow closed, frozen model")
        routes = {a: link.close() for a, link in links.items()}
        charges = {a: (link.fixed, link.fees) for a, link in links.items()}
        prices = budgets(charges, len(data["early"])+len(data["late"]))
    return dict(stats=stats, services=routes, prices=prices, host_cpu_ns=cpu()-start, wall_ns=now()-tick)


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    tick, start = now(), cpu()
    runs = {}
    for domain in DOMAINS:
        data, logs = panel(archive, domain)
        with offline():
            runs[domain] = asyncio.run(experiment(domain, worker, data))
        runs[domain]["screen"] = logs
    return dict(runs=runs, elapsed_ns=now()-tick, host_cpu_ns=cpu()-start, child_cpu_ns=child_cpu())


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), separators=(",", ":"), sort_keys=True))
