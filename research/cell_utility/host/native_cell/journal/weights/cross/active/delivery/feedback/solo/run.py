"""Eight private readers serving the same visible SDK trial. Publish no per-trial material."""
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
from ..allocation.policy import RULES, values
from ..allocation.run import project_panel
from ..drift.panel import TEACHERS
from ..frames.codec import take
from ..frames.reader import Capture
from ..insertion.model import payload, rows
from ..insertion.run import Bank, Gated
from .codec import CONTROL, FAIL, ROUTES, STEP, context, extract, packet, state_for, unpack_packet
from .engine import Choice
from .reader import EXTRA
from .verifier import CLOSE, VERIFIED, WITHDRAW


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


class Link:
    def __init__(self, k, child, reviewers):
        self.k, self.child, self.reviewers = k, child, reviewers
        self.index = ROUTES.index(k)
        self.choice = Choice(k)
        self.legs = defaultdict(Counter)
        self.costs, self.conditions = Counter(), Counter()
        self.missing = None
        self.grant = None

    def account(self, phase, start, sent, received):
        self.legs[phase].update(n=1, ns=now()-start, sent=sent, received=received)

    def control(self, phase, data, expected=OK):
        tick = now()
        self.child.stdin.write(CONTROL)
        put(self.child.stdin, data)
        capture = Capture(self.child.stdout)
        require(get(capture) == expected, "control "+phase)
        self.account(phase, tick, len(data)+5, len(capture.packet))

    def prepare(self, query, mask):
        require(self.missing is None, "retry before publishing another model")
        tick = now()
        self.child.stdin.write(query)
        self.child.stdin.flush()
        self.prepared = take(self.child.stdout, 1)
        self.account("prepare", tick, 1, len(self.prepared))
        require(self.prepared == bytes([mask]), "unconfirmed reader choice")

    def check_counts(self, commit):
        phase, op = ("commit", b"E") if commit else ("pending", b"Q")
        self.control(phase, op, bytes([self.choice.n, self.choice.learned]))

    def exchange(self, phase, raw, symbols, expected, lose=False):
        if self.missing is not None:
            require(raw == self.missing, "conflicting retry")
        tick = now()
        self.child.stdin.write(raw)
        self.child.stdin.flush()
        capture = Capture(self.child.stdout)
        status = unpack_packet(self.k, raw[:2])[2]
        result = extract(capture, self.k, len(symbols), context(self.k, self.prepared[0], status))
        self.account(phase, tick, len(raw), len(capture.packet))
        if lose:
            # Discard the complete packet before the caller may use its decoded value.
            self.missing = raw
            return None
        require(result == expected, "message "+phase)
        self.missing = None
        return bytes(capture.packet)

    def review(self, op, count, raw=b"", reply=b""):
        for mode, verifier in self.reviewers.items():
            tick = now()
            body = bytes([op+self.index, count])
            if op == 0:
                status = unpack_packet(self.k, raw[:2])[2]
                body += (raw if mode == "full" else context(self.k, self.prepared[0], status))+reply
            verifier.stdin.write(body)
            verifier.stdin.flush()
            require(take(verifier.stdout, 1) == VERIFIED, "reviewer refused")
            self.account(mode+{0: "", WITHDRAW: "_retire", CLOSE: "_close"}[op], tick, len(body), 1)

    def prove(self, seq, mask, observed, symbols):
        flag = state_for(self.k, seq, self.choice.retired)
        data, bits = payload(observed, values(mask))
        self.costs.update(bits=bits, octets=len(data), padding=8*len(data)-bits,
                          errors=sum((mask >> s & 1) != bool(y) for s, y in rows(observed)))
        self.conditions[str(flag)] += 1
        raw = packet(self.k, seq, data, flag)
        if seq == 1:
            self.exchange("truncated", packet(self.k, seq, b"", flag), symbols, FAIL)
        if self.k.startswith("X") and seq == 2:
            self.exchange("unauthorized", packet(self.k, seq, data, 0), symbols, FAIL)
        first = self.exchange("first", raw, symbols, (seq, mask, flag, 0, symbols), lose=seq == 1)
        if first is None:
            self.check_counts(False)
            try:
                self.prepare(bytes([STEP+5]), mask)
            except ValueError as exc:
                require(str(exc) == "retry before publishing another model", "other failure")
            else:
                raise ValueError("premature advance")
        again = self.exchange("lost_retry" if seq == 1 else "repeat",
                              raw, symbols, (seq, mask, flag, 1, symbols))
        if seq == 1:
            different = raw[:-1]+bytes([raw[-1] ^ 1])
            self.exchange("conflict", different, symbols, FAIL)
        self.check_counts(False)
        self.review(0, len(symbols), raw, first or again)
        self.choice.accept(seq, observed, flag)
        self.previous, self.last = raw, symbols

    def close_segment(self):
        self.check_counts(True)
        self.control("read", b"T", OK+bytes(self.last))

    def withdraw(self, owner):
        self.close_segment()
        require(owner.revoke(self.grant[2]) == 1, "grant")
        self.control("expired", b"T", DENY)
        self.exchange("expired_business", self.previous, self.last, FAIL)
        self.control("withdraw", b"W")
        self.review(WITHDRAW, self.choice.n)
        self.choice.retire()
        self.grant = None

    def finish(self):
        self.control("denied", b"T", DENY)
        self.control("close", b"Z")
        self.review(CLOSE, self.choice.n)
        require(self.child.wait(timeout=30) == 0 and not self.missing, "reader")
        return dict(costs=self.costs, learned=self.choice.learned, states=self.conditions)


class Fan:
    def __init__(self, stack):
        self.reviewers = {mode: stack.enter_context(client("verifier", mode)) for mode in ("minimal", "full")}
        self.links = {k: Link(k, stack.enter_context(client("reader")), self.reviewers) for k in ROUTES}

    def check(self, phase, packet):
        require(phase == "attach/L" and packet.startswith(b"I"), "single partition")
        for link in self.links.values():
            link.control("attach", b"I"+bytes([link.index])+packet[1:])


class Gate(Gated):
    def __init__(self, links, masks):
        super().__init__(links["Fs"].child, {"L": (None, values(masks["Fs"]))})
        self.links, self.masks, self.first = links, masks, True

    def predict(self, state, hint):
        query = bytes([STEP+5*int(self.first)+state])
        for k, link in self.links.items():
            link.prepare(query, self.masks[k])
        self.first = False
        return super().predict(state, hint)


async def experiment(domain, worker, feed, totals):
    started = now()
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        fan = Fan(stack)
        bank = Bank("L", tmp, domain, worker, fan, stack)
        links, owner = fan.links, bank.owner
        for k, link in links.items():
            if k not in RULES:
                link.grant = enroll(owner, LEARN)
                link.control("grant", b"G"+encoded([EXTRA, True, link.grant]))
        fees = Counter(start_ns=now()-started)
        for i, key in enumerate(sorted(feed, key=lambda z: (z[1], z[0]))):
            if i == len(feed)//2:
                for k in ("Xs", "Xc"):
                    links[k].withdraw(owner)
            masks = {k: link.choice.mask() for k, link in links.items()}
            require(masks["Fs"] == masks["Fc"] and masks["Xs"] == masks["Xc"], "choice diverged")
            gate = Gate(links, masks)
            t = now()
            for window in feed[key]:
                await score(owner, bank.shadow, gate, window)
            fees["sdk_ns"] += now()-t
            observed = tuple(gate.observed)
            require(observed and feed[key] == observed and not gate.intent, "not terminal")
            symbols = [v for _, v in rows(observed)]
            fees.update(steps=len(symbols), trials=1, windows=len(observed))
            for k in ROUTES[::1 if i % 2 else -1]:
                link = links[k]
                with owner.host._transaction():
                    owner._authorize(bank.shadow, SHADOW)
                    if link.grant is not None:
                        owner._authorize(link.grant, LEARN)
                link.prove(i+1, masks[k], observed, symbols)
        for link in links.values():
            link.close_segment()
        require(owner.revoke(bank.shadow[2]) == 1, "withdrawal")
        routes = {k: link.finish() for k, link in links.items()}
        for verifier in fan.reviewers.values():
            require(verifier.wait(timeout=30) == 0, "independent review")
        require(not owner.work, "unexpected training")
        for k, link in links.items():
            for phase, counters in link.legs.items():
                totals[k][phase].update(counters)
    return dict(usage=fees, routes=routes, elapsed_ns=now()-started)


def ledger():
    return {k: defaultdict(Counter) for k in ROUTES}


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    start = now()
    services, totals = {}, ledger()
    for domain in DOMAINS:
        tests, _ = project_panel(archive, domain, False)
        for t in TEACHERS:
            with offline():
                services[domain+"_"+t] = asyncio.run(experiment(domain, worker, tests[t], totals))
    return dict(elapsed_ns=now()-start, services=services, traffic=totals)


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), separators=(",", ":"), sort_keys=True))
