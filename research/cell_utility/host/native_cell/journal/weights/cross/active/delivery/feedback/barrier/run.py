"""All actual crossings are metered, including every byte of the independent raw transcript."""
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
    DENY)
from ..allocation.policy import RULES, values
from ..allocation.run import project_panel
from ..drift.panel import TEACHERS
from ..frames.codec import take
from ..frames.reader import Capture
from ..insertion.model import rows
from ..insertion.run import Bank, Gated
from ..solo.codec import FAIL, STEP, context, extract, state_for
from ..solo.reader import EXTRA
from ..solo.run import Link as Route, Fan as Ports
from ..solo.verifier import CLOSE, VERIFIED, WITHDRAW
from .codec import ARMS, CASES, NO_END, request, rule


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


class Link(Route):
    def __init__(self, label, case, child, reviewers):
        super().__init__(rule(label), child, reviewers)
        self.index = ARMS.index(label)
        self.label, self.case = label, case
        self.trace = bytearray()

    def prepare(self, query, mask):
        super().prepare(query, mask)
        self.trace.extend(query+self.prepared)

    def exchange(self, phase, raw, symbols, expected, lose=False):
        if self.missing is not None:
            require(raw == self.missing, "conflicting retry")
        tick = now()
        self.child.stdin.write(raw)
        self.child.stdin.flush()
        capture = Capture(self.child.stdout)
        status = self.flag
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
                status = self.flag
                body += (bytes(self.trace)+raw if mode == "full" else context(self.k, self.prepared[0], status))+reply
            verifier.stdin.write(body)
            verifier.stdin.flush()
            require(take(verifier.stdout, 1) == VERIFIED, "reviewer refused")
            self.account(mode+{0: "", WITHDRAW: "_retire", CLOSE: "_close"}[op], tick, len(body), 1)

    def prove(self, seq, mask, observed, symbols):
        self.flag = flag = state_for(self.k, seq, self.choice.retired)
        raw, bits, octets = request(self.case, self.label, seq, observed, mask, flag)
        self.costs.update(bits=bits, octets=octets, padding=8*octets-bits,
                          errors=sum((mask >> s & 1) != bool(y) for s, y in rows(observed)))
        self.conditions[str(flag)] += 1
        require(len(self.trace) == 2*(1 if self.case == "L" else len(symbols)), "unrecorded steps")
        if seq == 1:
            self.exchange("incomplete", NO_END, symbols, FAIL)
            wrong = request(self.case, self.label, seq+1, observed, mask, flag)[0]
            self.exchange("order", wrong, symbols, FAIL)
        if self.k == "Xc" and seq == 2:
            wrong = request(self.case, self.label, seq, observed, mask, 0)[0]
            self.exchange("unauthorized", wrong, symbols, FAIL)
        first = self.exchange("first", raw, symbols, (seq, mask, flag, 0, symbols), lose=seq == 1)
        if first is None:
            self.check_counts(False)
        retry = self.exchange("lost_retry" if seq == 1 else "repeat",
                              raw, symbols, (seq, mask, flag, 1, symbols))
        self.check_counts(False)
        self.review(0, len(symbols), raw, first or retry)
        self.choice.accept(seq, observed, flag)
        self.last = symbols
        self.trace.clear()

    def withdraw(self, owner):
        self.close_segment()
        require(owner.revoke(self.grant[2]) == 1, "grant")
        self.control("expired", b"T", DENY)
        self.exchange("expired_start", bytes([STEP+5]), self.last, FAIL)
        self.control("withdraw", b"W")
        self.review(WITHDRAW, self.choice.n)
        self.choice.retire()
        self.grant = None


class Fan(Ports):
    def __init__(self, stack, case):
        self.reviewers = {mode: stack.enter_context(client("verifier", case, mode))
                          for mode in ("minimal", "full")}
        self.links = {k: Link(k, case, stack.enter_context(client("reader", case)), self.reviewers)
                      for k in ARMS}


class Gate(Gated):
    def __init__(self, bank, links, masks, case):
        super().__init__(links["Fc"].child, {"L": (None, values(masks["Fc"]))})
        self.bank, self.case = bank, case
        self.links, self.masks, self.first = links, masks, True

    def predict(self, state, hint):
        owner = self.bank.owner
        with owner.host._transaction():
            owner._authorize(self.bank.shadow, SHADOW)
            for link in self.links.values():
                if link.grant is not None:
                    owner._authorize(link.grant, LEARN)
        if self.first or self.case != "L":
            query = bytes([STEP+5*int(self.first)+state])
            for k, link in self.links.items():
                link.prepare(query, self.masks[k])
        self.first = False
        return super().predict(state, hint)


async def experiment(domain, worker, feed, totals, case):
    started = now()
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        fan = Fan(stack, case)
        bank = Bank("L", tmp, domain, worker, fan, stack)
        links, owner = fan.links, bank.owner
        for k, link in links.items():
            if link.k not in RULES:
                link.grant = enroll(owner, LEARN)
                link.control("grant", b"G"+encoded([EXTRA, True, link.grant]))
        fees = Counter(start_ns=now()-started)
        for i, key in enumerate(sorted(feed, key=lambda z: (z[1], z[0]))):
            if i == len(feed)//2:
                links["Xc"].withdraw(owner)
            masks = {k: link.choice.mask() for k, link in links.items()}
            require(masks["D"] == masks["T"], "different fixed action")
            gate = Gate(bank, links, masks, case)
            t = now()
            for window in feed[key]:
                await score(owner, bank.shadow, gate, window)
            fees["sdk_ns"] += now()-t
            observed = tuple(gate.observed)
            require(observed and feed[key] == observed and not gate.intent, "not terminal")
            symbols = [v for _, v in rows(observed)]
            fees.update(steps=len(symbols), trials=1, windows=len(observed))
            for k in ARMS[::1 if i % 2 else -1]:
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
    return {k: defaultdict(Counter) for k in ARMS}


def run(worker, archive):
    require(version("openai-agents") == "0.28.0", "SDK")
    start = now()
    runs = {case: dict(services={}, traffic=ledger()) for case in CASES}
    index = 0
    for domain in DOMAINS:
        tests, _ = project_panel(archive, domain, False)
        for t in TEACHERS:
            for case in CASES[index:]+CASES[:index]:
                panel = runs[case]
                with offline():
                    service = experiment(domain, worker, tests[t], panel["traffic"], case)
                    panel["services"][domain+"_"+t] = asyncio.run(service)
            index = (index+1) % len(CASES)
    return dict(elapsed_ns=now()-start, runs=runs)


if __name__ == "__main__":
    gettempdir()
    print(json.dumps(run(*sys.argv[1:]), separators=(",", ":"), sort_keys=True))
