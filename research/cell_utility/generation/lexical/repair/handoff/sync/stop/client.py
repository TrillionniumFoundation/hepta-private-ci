"""Per-endpoint inference and a post-run check, without a terminal model heartbeat."""
from dataclasses import dataclass
from hashlib import sha256
import struct
import numpy as np

from ......data import require
from .... import fit
from ....context.explore import pack
from ...learn import initial, decision, learn
from ...service import Ordinary, order
from ...train import N, CACHE
from ..codec import send, receive
from ..stream import CONFIGS, COUNTERS

AUDIT = struct.Struct("<" + "H"*len(COUNTERS) + "41B32s")


@dataclass(frozen=True)
class Rule:
    label: str
    quota: int
    cap: int
    stop: bool = True


def schedules():
    for family, n in CONFIGS:
        quota, cap = (n, 41) if family == "E" else (41, n)
        base = family+str(n)
        yield Rule("old"+base, quota, cap, False)
        yield Rule(base, quota, cap)
    for n in (2, 3, 5, 6, 7, 8, 10, 12):
        yield Rule("P"+str(n), 41, n)
    for q in (1, 2, 4):
        for b in (2, 4, 8):
            if b > q:
                yield Rule(f"H{q}_{b}", q, b)


RULES = tuple(schedules())


def certified(common):
    return bool((common.sum(axis=1) == 1).all())


class Client:
    def __init__(self, service, indices, reader, writer):
        self.service = service
        self.indices = indices
        self.reader, self.writer = reader, writer
        self.live = initial()
        self.records = []
        self.lengths = []
        self.stats = dict.fromkeys(COUNTERS, 0)
        self.checksum = sha256()

    def advance(self, quota, cap):
        start = len(self.records)
        changes = 0
        for index in self.indices[start:]:
            bits = self.service.ask(index)
            chosen = decision(self.live, bits)
            consult = chosen < 0
            if consult:
                chosen = fit.hand(bits)
            result = self.service.execute(index, chosen)
            if consult:
                new = learn(self.live, bits, chosen, result.reported)
                changes += int(not np.array_equal(new, self.live))
                self.live = new
            self.records.append((index, consult, chosen, result))
            if changes >= quota or len(self.records)-start >= cap:
                break
        self.stats["changes"] += changes
        self.lengths.append(len(self.records)-start)

    def pull(self):
        self.live, peer_done, size = receive(self.reader, "D", self.live)
        self.checksum.update(pack(self.live))
        self.stats["received"] += size
        self.stats["waits"] += 1
        return peer_done

    def run(self, rule):
        n = len(self.indices)
        while len(self.records) < n:
            old = self.live
            self.advance(rule.quota, rule.cap)
            done = len(self.records) == n
            self.stats["sent"] += send(self.writer, "D", old, self.live, done)
            peer_done = self.pull()
            if rule.stop and certified(self.live):
                if not done:
                    stable = self.live
                    self.advance(n, n)
                    require(np.array_equal(stable, self.live), "certified tail cannot change")
                break
            if done and not peer_done:
                require(self.pull(), "last update from single active peer")
            elif not done and peer_done:
                old = self.live
                self.advance(n, n)
                self.stats["sent"] += send(self.writer, "D", old, self.live, True)
                break
        require(len(self.records) == n and sum(self.lengths) == n, "full assigned work")
        self.checksum.update(pack(self.live))

    def audit(self):
        # The strict rule reference cannot affect any decision or barrier of this run.
        for i, consult, action, result in self.records:
            _, expected, target = self.service.routine(i)
            drift = action != expected or result.final != target.final
            passed = result.success and not drift
            role = "teacher" if consult else "student"
            self.stats[role] += 1
            self.stats[role+"_writes"] += int(action).bit_count()
            self.stats["drift"] += int(drift)
            self.stats["passed"] += int(passed)
            self.stats["independent"] += int(passed and not consult)
        output = AUDIT.pack(*(self.stats[k] for k in COUNTERS), *self.lengths,
                            *([0]*(41-len(self.lengths))), self.checksum.digest())
        require(self.writer.write(output) == AUDIT.size, "post-service diagnostics")
        self.writer.flush()


def endpoint(repo, side, reader, writer):
    service = Ordinary(repo)
    for r in range(N):
        indices = order(r).reshape(2, 41)[side]
        previous = None
        for rule in RULES:
            node = Client(service, indices, reader, writer)
            node.run(rule)
            if not rule.stop:
                previous = node.records
            elif previous is not None:
                require(previous == node.records, "same consultations, actions and complete outcomes")
                previous = None
            node.audit()
    require(writer.write(CACHE.pack(*service.cache())) == CACHE.size, "cache diagnostics")
    writer.flush()
