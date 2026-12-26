"""One live decision at a time. Future schedule and outcomes stay outside the client."""
from collections import Counter
from time import perf_counter_ns as clock

from host import SHADOW
from stream_owner import require
from .......execute import search


STAGES = ("initial", "proposal", "dispatch", "tool", "handoff")
ARMS = ("answer", "hand", "native", "late")


class Client:
    def __init__(self, owner, arm, stats, ask=None, label=None, group=None, stamp=None):
        self.owner, self.arm, self.stats = owner, arm, stats
        self.ask, self.label, self.group, self.stamp = ask, label, group, stamp

    def local(self):
        with self.owner.host._transaction():
            self.owner._authorize(self.owner.reader, SHADOW)

    def query(self, frame, phase):
        log = self.stats["frames"].setdefault(phase, Counter())
        return self.ask(frame, log)

    def choose(self, x):
        if self.arm == "cold":
            return False
        if self.arm in ("answer", "late"):
            value = self.query(b"Q", "initial")
            if value:
                self.owner.check(None)
            return value
        if not self.query(b"V", "initial"):
            return False
        self.owner.check(self.stamp)
        t = clock()
        if self.arm == "native":
            worker, = self.group.jobs
            bit = worker.read(self.stamp.bundle, x, self.stats["execution"]["bind"]) >= 0
        else:
            require(self.arm == "hand" and self.label in (0, 1), "no current rule")
            bit = bool(self.label)
        self.stats["service"].update(model_ns=clock()-t, decisions=1)
        return bit

    def confirm(self, phase):
        if not self.query(b"V", phase):
            self.stats["service"].update(discarded=1)
            return False
        self.owner.check(self.stamp)
        return True

    async def execute(self, x, tick, make_market, *, approved=False):
        require(approved is True, "must approve this local task")
        self.local()
        tick("initial")
        early = self.arm != "late"
        pending = self.choose(x) if early else False
        for phase in ("proposal", "dispatch"):
            tick(phase)
            if pending:
                pending = self.confirm(phase)
        self.local()
        market = make_market()
        used = []
        client = self
        totals = self.stats["service"]

        class Guard:
            def probe(self, slot):
                require(slot == len(used) and slot < 2, "slot replay")
                if slot == 0:
                    tick("tool")
                    if early:
                        chosen = pending and client.confirm("tool")
                    else:
                        chosen = client.choose(x)
                    option = "D" if chosen else "S"
                else:
                    # Completion follows the attempted option and its public miss alone.
                    option = "S" if used[0] == "D" else "D"
                client.local()
                require(option not in used, "duplicate read")
                response = market.probe(option)
                used.append(option)
                if slot == 0:
                    tick("handoff")
                    if option == "D":
                        active = client.query(b"V", "handoff")
                        totals.update(handoff_inactive=int(not active),
                                      handoff_miss=int(not active and response == "E"))
                return response

        t = clock()
        result = await search(Guard(), (0, 1), approved=True)
        elapsed = clock()-t
        require(result in ("Y", "EY") and market.actual == used and
                len(used) == len(result), "actual outcome")
        totals.update(tasks=1, first_d=int(used[0] == "D"), reads=len(used), sdk_ns=elapsed)
        return int(used[0] == "D"), len(used)
