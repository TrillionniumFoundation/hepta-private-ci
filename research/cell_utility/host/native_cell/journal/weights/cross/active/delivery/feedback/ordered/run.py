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
from ..allocation.policy import RULES
from ..allocation.run import project_panel
from ..drift.panel import TEACHERS
from ..insertion.model import rows
from ..insertion.run import Bank
from ..solo.codec import FAIL, state_for
from ..solo.reader import EXTRA
from ..solo.run import Fan as Ports
from ..barrier.codec import ARMS, NO_END
from ..barrier.run import Link as Route, Gate
from .codec import CASES, request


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
    def prove(self, seq, mask, observed, symbols):
        self.flag = flag = state_for(self.k, seq, self.choice.retired)
        raw, octets = request(self.case, self.label, seq, observed, mask, flag)
        self.costs.update(octets=octets, empty=int(octets == 0),
                          errors=sum((mask >> s & 1) != bool(y) for s, y in rows(observed)))
        self.conditions[str(flag)] += 1
        require(len(self.trace) == 2, "unrecorded steps")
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


class Fan(Ports):
    def __init__(self, stack, case):
        self.reviewers = {mode: stack.enter_context(client("verifier", case, mode))
                          for mode in ("minimal", "full")}
        self.links = {k: Link(k, case, stack.enter_context(client("reader", case)), self.reviewers)
                      for k in ARMS}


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
            gate = Gate(bank, links, masks, "L")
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
