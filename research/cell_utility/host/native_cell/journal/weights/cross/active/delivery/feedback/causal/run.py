"""Ordinary offline terminal only. Consent is scoped per host, use, path and trial."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
from secrets import randbits
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import perf_counter_ns as now

from host import LEARN
from host.native_cell.exercise import offline
from host.native_cell.utility.replay import enroll, score
from prefix import DOMAINS, encoded
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, OK)
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.trial import (
    Gated, Link)
from ..allocation.policy import values
from ..allocation.run import project_panel
from ..drift.panel import TEACHERS
from ..insertion.model import payload, rows
from ..insertion.reader import DISPATCH, HEADER
from ..insertion.run import Bank
from .online import CHANNELS, LABELS, Certificate, Strategy, action, controls
from .reader import ADMIT, PURPOSE, SEED, SEQ, check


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
    def __init__(self, pipe, seq, masks):
        super().__init__(pipe.child, {"L": (None, values(masks["full_F"]))})
        self.pipe, self.seq, self.masks = pipe, seq, masks

    def predict(self, state, hint):
        self.pipe.check("decision", b"A"+DISPATCH.pack(self.seq, state),
                        action(self.masks, state).to_bytes(3, "big"))
        return super().predict(state, hint)


class Session:
    def __init__(self, bank, seed):
        self.bank = bank
        self.link = bank.link
        self.live = Strategy(seed)
        self.grants = {k: enroll(bank.owner, LEARN) for k in CHANNELS}
        self.link.check("extra", b"G"+encoded([PURPOSE, True, self.grants]))
        self.link.check("seed", b"S"+SEED.pack(seed))
        self.measures = defaultdict(Counter)
        self.results = {name: Certificate() for name in CHANNELS}
        self.timing = Counter()

    def valid(self):
        with self.bank.owner.host._transaction():
            check(self.bank.owner, self.bank.shadow, self.grants, self.live)

    def settle(self, actual, masks):
        seq = self.live.seq
        symbols = bytes(y for _, y in rows(actual))
        sizes = {}
        for i, k in enumerate(LABELS):
            word, length = payload(actual, values(masks[k]))
            ref = DISPATCH.pack(seq, i)
            frame = b"P"+HEADER.pack(seq, i, len(actual))+word
            self.link.check("deliver/"+k, frame, OK+ref)
            self.link.check("duplicate", frame, b"D"+ref)
            self.link.check("audit", b"V"+ref, OK+symbols)
            sizes[k] = len(word), length
        consent = controls(seq, self.live.books["revoke"] is None)
        receipt = ADMIT.pack(seq, *consent)
        self.link.check("feedback", b"U"+receipt, OK+receipt)
        self.valid()
        start = now()
        assessed = self.live.settle(seq, consent, actual)
        self.timing["update_ns"] += now()-start
        self.link.check("duplicate_feedback", b"U"+receipt, b"D"+receipt)
        self.receipt, self.visible = receipt, SEQ.pack(seq)+symbols
        return consent, sizes, assessed

    def retire(self):
        owner = self.bank.owner
        require(owner.revoke(self.grants["revoke"][2]) == 1, "extra revocation")
        self.link.check("expired", b"U"+self.receipt, DENY)
        self.link.check("withdraw", b"W")
        self.live.retire()
        self.valid()

    async def serve(self, script, rank, retired):
        self.valid()
        start = now()
        seq = self.live.seq+1
        masks, weights = self.live.choose(seq)
        require(all(masks["missing_"+p] == masks["deny_"+p] for p in "BIFH"), "unequal feedback histories")
        if retired:
            require(all(masks["revoke_"+p] == masks["D"] for p in "BIFH"), "nonlocal fallback")
        self.timing["choose_ns"] += now()-start
        self.link.check("begin", b"R"+SEQ.pack(seq), OK+bytes(masks[k] for k in LABELS))
        gate = Gate(self.link, seq, masks)
        start = now()
        for window in script:
            await score(self.bank.owner, self.bank.shadow, gate, window)
        self.timing["sdk_ns"] += now()-start
        actual = tuple(gate.observed)
        require(actual == script and actual and not gate.intent, "terminal evidence")
        self.valid()
        flags, sizes, points = self.settle(actual, masks)
        for branch, flag in zip(CHANNELS, flags, strict=True):
            self.results[branch].add(flag, weights[branch], masks[branch+"_H"], points)
            self.timing[branch+"_"+str(flag)] += 1
        obs = list(rows(actual))
        for group in ("all", "trial"+str(rank), "after" if retired else "before"):
            self.measures[group].update(n=1, windows=len(actual), steps=len(obs))
            for k in LABELS:
                m = masks[k]
                e, width, bill = points[m]
                require((bill, width) == sizes[k], "meter drift")
                self.measures[group].update({k+"_error": e, k+"_bits": width, k+"_B": bill,
                                             k+"_pad": bill*8-width})
        self.timing.update(steps=len(obs))

    def finish(self):
        self.link.check("read", b"T", OK+self.visible)
        require(self.bank.owner.revoke(self.bank.shadow[2]) == 1, "final permission")
        self.link.check("denied", b"T", DENY)
        result = json.loads(self.link.ask("close", b"Z"))
        require(not self.bank.owner.work and self.link.child.wait(timeout=30) == 0
                and result == dict(trials=len(LABELS)*self.live.seq, settlements=self.live.seq,
                                   symbols=len(LABELS)*self.timing["steps"]), "use mismatch")
        require(self.live.books["revoke"] is None, "withdrawal not seen")
        for k in ("full", "deny", "missing"):
            require(self.live.books[k].trials == self.results[k].n, "unauthorized updates")
        return dict(status=result, ipc=self.link.account, timing=self.timing,
                    groups=self.measures, bounds={k: b.result() for k, b in self.results.items()})


async def experiment(domain, worker, held, seed):
    with TemporaryDirectory() as tmp, client() as pipe, ExitStack() as stack:
        bank = Bank("L", tmp, domain, worker, pipe, stack)
        session = Session(bank, seed)
        switch = len(held)//2
        require(switch > 0, "no retirement opportunity")
        for n, key in enumerate(sorted(held, key=lambda z: (z[1], z[0]))):
            if n == switch:
                session.retire()
            await session.serve(held[key], key[1]+1, n >= switch)
        return dict(seed=seed, **session.finish())


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    start = now()
    result = {}
    for domain in DOMAINS:
        test, usage = project_panel(archive, domain, False)
        for t in TEACHERS:
            seed = randbits(48)
            with offline():
                answer = asyncio.run(experiment(domain, worker, test[t], seed))
            result[domain+"_"+t] = dict(inventory=usage[t], **answer)
    return dict(elapsed_ns=now()-start, services=result)


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), separators=(",", ":"), sort_keys=True))
