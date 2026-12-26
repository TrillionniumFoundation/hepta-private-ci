"""Two private pipes, one visible SDK service. Only synthetic and public structure."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import perf_counter_ns as now

from host import LEARN, SHADOW
from host.native_cell.exercise import offline
from host.native_cell.utility.replay import enroll, score
from prefix import DOMAINS, encoded
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, OK, get, put)
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.trial import Gated
from ..causal.reader import PURPOSE
from ..causal.online import CHANNELS
from ..frames.reader import Capture
from ..allocation.policy import values
from ..allocation.run import project_panel
from ..drift.panel import TEACHERS
from ..insertion.model import payload, rows
from ..insertion.reader import DISPATCH
from ..insertion.run import Bank
from .codec import CONTROL, ERROR, LABELS, PENDING, consent, read_reply, request, update
from .engine import History


class Link:
    def __init__(self, child, joint):
        self.child, self.joint = child, joint
        self.legs = defaultdict(Counter)

    def call(self, kind, packet, *, control=False, lose=False):
        tick = now()
        pipe = self.child.stdin
        capture = Capture(self.child.stdout)
        if control:
            pipe.write(CONTROL)
            put(pipe, packet)
            result = get(capture)
        else:
            pipe.write(packet)
            pipe.flush()
            result = read_reply(capture, self.joint)
        self.legs[kind].update(n=1, ns=now()-tick, sent=len(packet)+5*control,
                               received=len(capture.packet), lost=int(lose))
        if not lose:
            return result


@contextmanager
def client(joint):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".reader", "joint" if joint else "split"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield Link(child, joint)
        finally:
            if child.poll() is None:
                child.stdin.close()
                child.wait(timeout=30)


class Both:
    def __init__(self, p, q):
        self.ports = (p, q)
        self.child = p.child

    def check(self, kind, packet, answer=OK):
        for link in self.ports:
            got = link.call(kind, packet, control=True)
            require(got == answer, "independent control")


class Gate(Gated):
    def __init__(self, pair, seq, history):
        super().__init__(pair.child, {"L": (None, values(history.masks()[4]))})
        self.pair, self.seq, self.history = pair, seq, history

    def predict(self, state, hint):
        self.pair.check("prepare", b"A"+DISPATCH.pack(self.seq, state), self.history.choice(state))
        return super().predict(state, hint)


class Session:
    def __init__(self, bank, pair):
        self.bank, self.pair = bank, pair
        self.grants = {k: enroll(bank.owner, LEARN) for k in CHANNELS}
        pair.check("extra", b"G"+encoded([PURPOSE, True, self.grants]))
        self.history = History()
        self.costs = defaultdict(Counter)
        self.fees = Counter()

    def close_segment(self):
        self.pair.check("boundary", b"E", encoded(self.history.work))
        self.pair.check("read", b"T", OK+self.last)

    def withdraw(self):
        self.close_segment()
        require(self.bank.owner.revoke(self.grants["revoke"][2]) == 1, "grant")
        self.pair.check("expired", b"T", DENY)
        for link in self.pair.ports:
            require(link.call("retired", self.previous[link.joint]) == ERROR, "expired business")
        self.pair.check("withdraw", b"W")
        self.history.retire()

    def prove(self, seq, i, label, mask, observed, ys, status):
        data, bits = payload(observed, values(mask))
        branch = self.costs[label]
        branch.update(bits=bits, octets=len(data), padding=8*len(data)-bits,
                      errors=sum(((mask >> s) & 1) != int(v != 0) for s, v in rows(observed)))
        for link in self.pair.ports[::1 if seq % 2 else -1]:
            tag = status if link.joint else PENDING
            packet = request(i, seq, len(observed), data, tag, link.joint)
            if i == 0 and seq == 1:
                bad = request(i, seq, len(observed), b"", tag, link.joint)
                require(link.call("bad_business", bad) == ERROR, "business cannot become a denial")
            if i == 5 and seq == 3 and link.joint:
                bad = request(i, seq, len(observed), data, 0, True)
                require(link.call("bad_permission", bad) == ERROR, "unapproved status")
            result = link.call("first/"+label, packet, lose=seq == 1)
            evidence = i, seq, mask, ys, tag
            if seq > 1:
                require(result == (*evidence, 0), "first receipt")
            else:
                require(result is None, "unavailable packet")
                if i == 0:
                    denied = link.call("early", b"A"+DISPATCH.pack(2, 0), control=True)
                    require(denied == DENY, "premature advance")
            retry = link.call(("lost_retry/" if seq == 1 else "repeat/")+label, packet)
            require(retry == (*evidence, 1), "recovered receipt")
            if not link.joint and i >= 4:
                if seq == 3 and i == 5:
                    require(link.call("bad_permission", update(i, seq, 0)) == ERROR, "false assent")
                change = update(i, seq, status)
                confirmed = link.call("update/"+label, change)
                require(confirmed == (i, seq, status, 0), "no separate update")
                require(link.call("update_repeat/"+label, change) == (i, seq, status, 1), "changed condition")
            if i == 7:
                self.previous[link.joint] = packet
        return status

    async def trial(self, seq, script):
        owner, shadow = self.bank.owner, self.bank.shadow
        gate = Gate(self.pair, seq, self.history)
        t = now()
        for window in script:
            await score(owner, shadow, gate, window)
        self.fees["sdk_ns"] += now()-t
        observed = tuple(gate.observed)
        require(observed and script == observed and not gate.intent, "not terminal")
        ys = [v for _, v in rows(observed)]
        self.fees.update(steps=len(ys), trials=1, windows=len(observed))
        self.previous = {}
        flags = {}
        for i, (k, value) in enumerate(zip(LABELS, self.history.masks(), strict=True)):
            status = consent(i, seq, self.history.retired)
            flags[i] = self.prove(seq, i, k, value, observed, ys, status)
        self.pair.check("staged", b"Q", encoded(self.history.work))
        with owner.host._transaction():
            owner._authorize(shadow, SHADOW)
            for k, grant in self.grants.items():
                if k != "revoke" or not self.history.retired:
                    owner._authorize(grant, LEARN)
        self.history.apply(seq, observed, flags)
        self.last = bytes(ys)

    def finish(self):
        self.close_segment()
        require(self.bank.owner.revoke(self.bank.shadow[2]) == 1, "final approval")
        self.pair.check("denied", b"T", DENY)
        stats = dict(deliveries=len(LABELS)*self.fees["trials"], events=len(LABELS)*self.fees["steps"],
                     conditions=4*self.fees["trials"])
        self.pair.check("close", b"Z", encoded(dict(work=self.history.work, stats=stats)))
        require(not self.bank.owner.work, "unexpected fitting")
        for link in self.pair.ports:
            require(link.child.wait(timeout=30) == 0, "reader")
        return dict(usage=self.fees, work=self.history.work, stats=stats, costs=self.costs,
                    split=self.pair.ports[0].legs, joint=self.pair.ports[1].legs)


async def experiment(domain, worker, feed):
    with TemporaryDirectory() as tmp, ExitStack() as stack, client(False) as a, client(True) as b:
        pair = Both(a, b)
        session = Session(Bank("L", tmp, domain, worker, pair, stack), pair)
        for i, key in enumerate(sorted(feed, key=lambda z: (z[1], z[0]))):
            if i == len(feed)//2:
                session.withdraw()
            await session.trial(i+1, feed[key])
        return session.finish()


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    start = now()
    out = {}
    for d in DOMAINS:
        tests, _ = project_panel(archive, d, False)
        for t in TEACHERS:
            with offline():
                out[d+"_"+t] = asyncio.run(experiment(d, worker, tests[t]))
    return dict(elapsed_ns=now()-start, services=out)


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), separators=(",", ":"), sort_keys=True))
