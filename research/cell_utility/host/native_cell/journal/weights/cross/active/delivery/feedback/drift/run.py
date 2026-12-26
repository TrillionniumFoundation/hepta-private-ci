"""Public, offline SDK projection with a separately authorized receiving interpreter."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import offline, trial
from host.native_cell.utility.reader import catalog
from host.native_cell.utility.replay import enroll, score
from prefix import DOMAINS, encoded, root
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.codec import encode, measure, rows
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import DENY, OK, PURPOSE, Metered, permit
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.trial import Gated, Link
from .panel import TEACHERS, load, schedule
from .wire import ACK, ARMS, HEADER, ONLINE, History, counts, origin, source, validate


class Arm:
    def __init__(self, name, folder, worker, domain, stack, wire):
        self.name = name
        self.i = ARMS.index(name)
        self.path = folder/str(self.i)
        t = clock()
        host = Controller(self.path, domain, create=True)
        stack.callback(host.close)
        self.owner = Metered(Endpoint(host, catalog(domain)), worker)
        self.shadow = enroll(self.owner, SHADOW)
        permit(self.owner, self.shadow, True)
        self.local = enroll(self.owner, LEARN) if name in ONLINE else None
        self.wire = wire
        self.stats = Counter(host_ns=clock()-t)
        self.groups = defaultdict(Counter)

    async def teach(self, examples):
        t = clock()
        leases = {}
        for j, (teacher, window) in enumerate(examples):
            if teacher not in leases:
                leases[teacher] = enroll(self.owner, LEARN)
            key = root(["drift", self.name, j])
            require(await trial(self.owner, leases[teacher], key, batches=window) == "learned",
                    "missing teacher")
            self.stats.update(windows=1, decisions=len(window)+1, calls=sum(window))
        self.stats.update(teach_ns=clock()-t, teachers=len(leases))
        self.last = None
        t = clock()
        stamp, native, prior = origin(self.owner, self.shadow, self.name)
        require(prior == counts([w for _, w in examples]), "matched prior counts")
        self.history = History(self.name, prior, native)
        self.stamp = stamp
        config = dict(approved=True, purpose=PURPOSE, domain=self.owner.endpoint.domain,
                      worker=str(self.owner.worker), name=self.i, path=str(self.path),
                      model=[stamp, native], shadow=self.shadow, feedback=self.local,
                      update_approved=self.local is not None)
        self.wire.check(self.name+"/attach", b"I"+encoded(config))
        self.stats.update(bind_ns=clock()-t)

    def valid(self):
        with self.owner.host._transaction():
            validate(self.owner, self.shadow, self.stamp, self.local)

    def predict(self, restart):
        self.valid()
        return self.history.predict(restart)

    def deliver(self, actual, q, restart, rotation, phase):
        self.valid()
        seq = self.history.n+1
        t = clock()
        data = encode(actual, q)
        time = clock()-t
        request = b"P"+HEADER.pack(self.i, seq, len(actual), restart)+data
        lane = self.name+"/"
        self.wire.check(lane+"serve", request, OK+ACK.pack(seq))
        self.valid()
        self.history.add(actual, restart)
        self.wire.check(lane+"repeat", request, b"D"+ACK.pack(seq))
        evidence = self.wire.ask(lane+"audit", b"V"+bytes([self.i]))
        symbols = [y for _, y in rows(actual)]
        require(json.loads(evidence) == [seq, q, symbols], "consumer evidence mismatch")
        self.last = request
        summary = Counter(trials=1, windows=len(actual), payload=len(data), codec_ns=time,
                          sent=4+len(request), receipts=4+1+ACK.size,
                          usage=4+len(request)+4+1+ACK.size)
        if q is not None:
            metrics, _ = measure(actual, q)
            summary.update(metrics)
        for key in ("all", "rotation"+str(rotation), phase):
            self.groups[key].update(summary)

    def revoke(self):
        require(self.last is not None, "empty service arm")
        grant = self.local if self.local is not None else self.shadow
        require(self.owner.revoke(grant[2]) == 1, "revoke")
        self.wire.check(self.name+"/retired", self.last, DENY)
        self.wire.check(self.name+"/denied", b"V"+bytes([self.i]), DENY)

    def result(self, receiver):
        def bytes_of(m):
            return m["sent"]+m["received"]
        ipc = {k.split("/")[1]: v for k, v in self.wire.account.items() if k.startswith(self.name+"/")}
        require(bytes_of(ipc["serve"]) == self.groups["all"]["usage"], "incomplete fee")
        app = bytes_of(ipc["attach"])+bytes_of(ipc["serve"])
        work = self.owner.work+Counter(receiver)
        native = sum(v for k, v in work.items() if k.endswith(("_in", "_out")))
        return dict(training=self.stats, groups=self.groups, ipc=ipc,
                    sender=self.owner.work, receiver=receiver, application_B=app,
                    with_native_B=app+native, full_B=sum(map(bytes_of, ipc.values()))+native)


@contextmanager
def client():
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".wire"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            yield Link(proc)
        finally:
            if proc.poll() is None:
                proc.stdin.close()
                proc.wait(timeout=30)


async def serve(arms, held, wire):
    common = Counter()
    phases = defaultdict(Counter)
    n = len(held[TEACHERS[0]])
    covered = set()
    for rotation in range(3):
        restart = True
        for index, teacher, phase in schedule(n, rotation):
            require((index, teacher) not in covered, "trial reuse within arm")
            covered.add((index, teacher))
            script = held[teacher][index]
            if not script:
                common.update(skipped=1)
                continue
            t = clock()
            frozen = {name: arm.predict(restart) for name, arm in arms.items()}
            gate = Gated(wire.child, dict(L=(None, frozen["equal"]),
                                          **{k: (None, v) for k, v in frozen.items() if v is not None}))
            common.update(prepare_ns=clock()-t)
            t = clock()
            for window in script:
                await score(arms["equal"].owner, arms["equal"].shadow, gate, window)
            common.update(sdk_ns=clock()-t, trials=1, windows=len(script))
            common.update(gate.host)
            observed = tuple(gate.observed)
            require(observed == script and not gate.intent, "unsettled SDK")
            phases[phase].update(counts_of(observed))
            for name, arm in arms.items():
                arm.deliver(observed, frozen[name], restart, rotation, phase)
            restart = False
    require(len(covered) == 3*n, "incomplete teacher rotation")
    return common, phases


def counts_of(observed):
    history = Counter()
    for state, signal in rows(observed):
        history.update({str(state)+"."+str(signal): 1})
    return history


async def experiment(domain, worker, summary, students, held):
    with TemporaryDirectory() as tmp, ExitStack() as stack, client() as wire:
        arms = {name: Arm(name, Path(tmp), worker, domain, stack, wire) for name in ARMS}
        for name, arm in arms.items():
            await arm.teach(students[source(name)])
        common, phases = await serve(arms, held, wire)
        for arm in arms.values():
            arm.revoke()
        costs = json.loads(wire.ask("close", b"Z"))
        require(wire.child.wait(timeout=30) == 0, "client exit")
        return dict(source=summary, sdk=common, phases=phases,
                    closing=wire.account["close"],
                    arms={k: a.result(costs[a.i]) for k, a in arms.items()})


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    t = clock()
    results = {}
    for domain in DOMAINS:
        before = clock()
        material = load(archive, domain)
        start = clock()
        with offline():
            report = asyncio.run(experiment(domain, Path(worker), *material))
        results[domain] = dict(load_ns=start-before, run_ns=clock()-start, **report)
    return dict(elapsed_ns=clock()-t, domains=results)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
