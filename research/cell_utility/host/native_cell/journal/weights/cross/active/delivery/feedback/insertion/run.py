"""Public projections only. The student and the consumer see no future trial or teacher label."""
import asyncio
from collections import Counter
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import perf_counter_ns as now

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import offline, trial
from host.native_cell.utility.reader import catalog
from host.native_cell.utility.replay import enroll, score
from prefix import DOMAINS, encoded, root
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, OK, PURPOSE, Metered, current, permit, readout)
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.trial import (
    Gated, Link)
from ..drift.panel import TEACHERS, load
from .model import ARMS, add, bitmask, payload, plans, rows, votes
from .reader import DISPATCH, HEADER, MASK
from .stats import Ledger


@contextmanager
def client():
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".reader"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        try:
            yield Link(process)
        finally:
            if process.poll() is None:
                process.stdin.close()
                process.wait(timeout=30)


class Gate(Gated):
    def __init__(self, pair, choices):
        super().__init__(pair.link.child, {k: (None, q) for k, q in choices.items() if q is not None})
        self.pair, self.tables, self.hints = pair, choices, []

    def predict(self, state, hint):
        self.pair.link.check("decision", b"A"+DISPATCH.pack(self.pair.seq, state),
                             MASK.pack(bitmask(self.tables, state)))
        self.hints.append(hint)
        return super().predict(state, hint)


class Bank:
    def __init__(self, p, folder, domain, worker, link, stack):
        self.p, self.link = p, link
        path = Path(folder)/p
        self.fees = Counter()
        start = now()
        host = Controller(path, domain, create=True)
        stack.callback(host.close)
        self.owner = Metered(Endpoint(host, catalog(domain)), worker)
        self.shadow = enroll(self.owner, SHADOW)
        permit(self.owner, self.shadow, True)
        self.fees.update(host_ns=now()-start)
        config = dict(name=p, worker=str(self.owner.worker), domain=domain, path=str(path),
                      shadow=self.shadow, purpose=PURPOSE, approved=True)
        self.link.check("attach/"+p, b"I"+encoded(config))
        self.issued = 0
        self.key = None

    async def teach(self, windows, label):
        start = now()
        grant = enroll(self.owner, LEARN)
        for actual in windows:
            self.issued += 1
            key = root(["cross-source-insertion", self.p, self.issued])
            require(await trial(self.owner, grant, key, batches=actual) == "learned", "teaching")
        self.fees[label+"_ns"] += now()-start
        self.fees[label+"_windows"] += len(windows)
        return grant

    def bind(self, label, target):
        start = now()
        stamp, q, counts = readout(self.owner, self.shadow)
        require(target == counts, "direct and refitted counts disagree")
        self.fees["score_ns"] += now()-start
        if self.key is not None:
            require(self.version != stamp, "no revision change")
            self.probe(DENY)
            self.fees[label+"_equal_table"] += int(q == self.q)
        self.key = 1+10000*"LCFJ".index(self.p) if self.key is None else self.key+1
        self.counts, self.q, self.version = counts, q, stamp
        self.link.check("bind/"+self.p, b"B"+encoded([self.key, self.p, stamp, q]))
        self.probe(OK)

    def probe(self, answer):
        self.link.check(("active/" if answer == OK else "stale/")+self.p,
                        b"K"+str(self.key).encode(), answer)

    def retire(self, grant):
        start = now()
        require(self.owner.host.revoke(grant[1]), "already gone")
        self.fees.update(revoke_ns=now()-start, revokes=1)

    def valid(self):
        with self.owner.host._transaction():
            require(current(self.owner, self.shadow) == self.version, "sender binding")


class Panel:
    def __init__(self, domain, folder, worker, link, stack):
        self.link, self.domain, self.seq = link, domain, 0
        self.parts = {p: Bank(p, folder, domain, worker, link, stack) for p in "LCFJ"}
        self.usage = Counter()

    async def prepare(self, students):
        self.prior = votes([w for _, w in students])
        for bank in self.parts.values():
            for t in TEACHERS:
                await bank.teach([w for teacher, w in students if teacher == t], "prior")
            bank.bind("prior", self.prior)
            bank.probe(OK)
        require(all(b.counts == self.prior for b in self.parts.values()), "base")

    async def insert(self, local, foreign):
        self.seq += 1
        holds = []
        for p, source, contribution in (("C", "own", local), ("F", "other", foreign),
                                        ("J", "own", local), ("J", "other", foreign)):
            if not contribution:
                continue
            bank = self.parts[p]
            delta = votes(contribution)
            holds.append((bank, await bank.teach(contribution, source)))
            bank.bind(source, add(bank.counts, delta))
            if p == "J" and source == "own":
                require(bank.q == self.parts["C"].q, "different intermediate refit")
        for bank in self.parts.values():
            bank.valid()
        slots = {p: bank.key for p, bank in self.parts.items()}
        tables, support = plans({p: (b.q, b.counts) for p, b in self.parts.items()})
        self.link.check("begin", b"R"+encoded([self.seq, slots]))
        return holds, tables, support

    async def run(self, script, tables):
        gate = Gate(self, tables)
        primary = self.parts["L"]
        start = now()
        for window in script:
            await score(primary.owner, primary.shadow, gate, window)
        actual = tuple(gate.observed)
        require(actual == script and actual and not gate.intent, "no complete terminal")
        self.usage.update(sdk_with_choices_ns=now()-start, windows=len(actual), trials=1)
        return actual, gate.hints

    def settle(self, actual, choices):
        sizes, records = {}, {}
        symbols = bytes(y for _, y in rows(actual))
        for bank in self.parts.values():
            bank.valid()
        for i, k in enumerate(ARMS):
            start = now()
            body, width = payload(actual, choices[k])
            request = b"P"+HEADER.pack(self.seq, i, len(actual))+body
            self.usage[k+"_coding_ns"] += now()-start
            ref = DISPATCH.pack(self.seq, i)
            self.link.check("deliver/"+k, request, OK+ref)
            self.link.check("duplicate/"+k, request, b"D"+ref)
            self.link.check("verify/"+k, b"V"+ref, OK+symbols)
            sizes[k] = len(body), width
            records[k] = (request, ref)
        return sizes, records, symbols

    def restore(self, holds, records, symbols):
        for bank, grant in reversed(holds):
            bank.retire(grant)
        if holds:
            for p in "CFJ":
                self.parts[p].bind("restored", self.prior)
            for k in ("C", "F", "J", "G", "H", "pool"):
                request, ref = records[k]
                self.link.check("retired/"+k, request, DENY)
                self.link.check("denied/"+k, b"V"+ref, DENY)
        self.parts["L"].probe(OK)
        request, ref = records["L"]
        self.link.check("fallback", request, b"D"+ref)
        self.link.check("fallback_verify", b"V"+ref, OK+symbols)
        self.link.check("finish", b"E")

    def close(self):
        # Revoking a fresh unused native approval changes the epoch, but no numeric evidence.
        bank = self.parts["J"]
        spare = enroll(bank.owner, LEARN)
        before = bank.q
        require(bank.owner.revoke(spare[2]) == 1, "unused permission")
        bank.bind("same", self.prior)
        require(before == bank.q, "unexpected value change")
        self.parts["L"].probe(OK)
        result = json.loads(self.link.ask("close", b"Z"))
        require(self.link.child.wait(timeout=30) == 0 and result["stats"]["deliveries"] == self.seq*len(ARMS),
                "incomplete delivery")
        for k, b in self.parts.items():
            reader = result["readers"][k]
            require(all(reader[i] == v for i, v in b.owner.work.items()
                        if i.startswith("Score") and not i.endswith("_ns")), "different scoring")
        return dict(outcome=result, usage=self.usage, ipc=self.link.account,
                    senders={p: bank.owner.work for p, bank in self.parts.items()},
                    stages={p: bank.fees for p, bank in self.parts.items()})


def match(previous, index):
    if not previous:
        return (), ()
    own, other = previous[TEACHERS[index]], previous[TEACHERS[(index+1) % len(TEACHERS)]]
    m = min(4, len(own), len(other))
    require(m > 0, "incomplete previous trial")
    return own[-m:], other[-m:]


async def experiment(domain, worker, students, held, ledger):
    with TemporaryDirectory() as tmp, ExitStack() as stack, client() as endpoint:
        panel = Panel(domain, tmp, worker, endpoint, stack)
        await panel.prepare(students["equal"])
        previous = {}
        for i in range(len(held["gpt"])):
            completed = {}
            for j, teacher in enumerate(TEACHERS):
                local, foreign = match(previous, j)
                holds, tables, support = await panel.insert(local, foreign)
                actual, hints = await panel.run(held[teacher][i], tables)
                sizes, records, symbols = panel.settle(actual, tables)
                ledger.add(domain, teacher, local, foreign, actual, tables, support, hints, sizes)
                panel.restore(holds, records, symbols)
                completed[teacher] = actual
            previous = completed
        return panel.close()


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    start = now()
    ledger, services = Ledger(), {}
    for domain in DOMAINS:
        before = now()
        inventory, students, held = load(archive, domain)
        with offline():
            report = asyncio.run(experiment(domain, worker, students, held, ledger))
        services[domain] = dict(inventory=inventory, elapsed_ns=now()-before, **report)
    return dict(elapsed_ns=now()-start, services=services, decisions=ledger.summary())


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
