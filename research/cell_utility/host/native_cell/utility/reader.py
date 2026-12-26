"""Trusted separate receiving host. Private local IPC only. No script or archive arguments."""
from contextlib import closing
import json
import sys
from time import perf_counter_ns

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import ALIAS, CATALOG
from host.native_cell.owner import Native, check_matrix, expected
from prefix import Q, encoded
from stream_owner import require


def catalog(domain):
    return CATALOG if domain == "airline" else {ALIAS: "get_order_details"}


def pooled(rows):
    return expected([[sum(col) for col in zip(*rows)]])[0]


def blend(prior, local):
    n = sum(local)+8
    return (8*prior+Q*local[1]+n//2)//n


class Ledger:
    """Only approved, complete trials enter temporary local counters. Shared statistics stay frozen."""

    def __init__(self, owner, shadow, feedback, *, approved=False):
        require(approved is True, "explicit within-trial feedback approval")
        self.owner, self.grant, self.feedback = owner, shadow, feedback
        with owner.host._transaction():
            self.epoch = owner._epoch()
            self.version = owner.host._store._read()[-1]
            self.check()
            rows = [[0, 0] for _ in range(5)]
            for raw, in owner.db.execute("SELECT counts FROM cell_counts"):
                for pair, add in zip(rows, check_matrix(json.loads(raw)), strict=True):
                    pair[0] += add[0]
                    pair[1] += add[1]
            self.ordinary = expected(rows)
            self.pool = pooled(rows)
            self.two = [pooled(rows[:1]), pooled(rows[1:])]
        self.local = None
        self.pending = []

    def check(self):
        self.owner._authorize(self.grant, SHADOW)
        self.owner._base(self.grant[0], self.feedback, LEARN)
        require(self.epoch == self.owner._epoch() and self.version == self.owner.host._store._read()[-1],
                "replaced frozen version")

    def start(self):
        with self.owner.host._transaction():
            self.check()
            require(not self.pending, "unsettled predictions")
            self.local = [[0, 0] for _ in range(5)]
        return True

    def predict(self, state, hint):
        require(self.local is not None and type(hint) is int and hint in (-1, 0, 1)
                and type(state) is int and len(self.pending) < 65, "prediction request")
        valid = ((0,), (1, 2), (3, 4))[min(len(self.pending), 2)]
        require(state in valid, "prefix order")
        with self.owner.host._transaction():
            self.check()
        start = perf_counter_ns()
        scores = self.owner.consume(*self.grant)
        elapsed = perf_counter_ns()-start
        require(scores == self.ordinary, "five-counter mismatch")
        prior = self.two[int(state > 0)]
        pair = self.local[state]
        p = dict(pool=self.pool, two=prior, cell=scores[state], local=expected([pair])[0],
                 blend_two=blend(prior, pair), blend_cell=blend(scores[state], pair))
        prepare = int(p["cell"] > Q//2)
        with self.owner.host._transaction():
            self.check()
        self.pending.append((state, hint, p, prepare))
        return [prepare, p["cell"], elapsed]

    def settle(self, turns, approved):
        require(approved is True and type(turns) is list and len(turns) == len(self.pending) > 0
                and all(type(x) is int for x in turns) and turns[-1] == 0
                and all(x in (1, 2) for x in turns[:-1]), "terminal evidence")
        rows = []
        local = [pair.copy() for pair in self.local]
        for i, (state, hint, p, prepare) in enumerate(self.pending):
            require(state == (0 if i == 0 else turns[i-1]+2*int(i > 1)), "wrong confirmed prefix")
            y = int(turns[i] != 0)
            local[state][y] += 1
            rows.append([state, hint, p, y, int(prepare != y)])
        with self.owner.host._transaction():
            self.check()
        self.local = local
        self.pending.clear()
        return rows

    def accept(self, msg):
        try:
            if msg == ["trial"]:
                return self.start()
            if msg == ["abort"]:
                self.pending.clear()
                return True
            if msg[0] == "predict" and len(msg) == 3:
                return self.predict(msg[1], msg[2])
            if msg[0] == "settle" and len(msg) == 3:
                return self.settle(msg[1], msg[2])
            raise ValueError("unknown request")
        except BaseException:
            self.pending.clear()
            self.local = None
            raise


def reply(obj):
    sys.stdout.buffer.write(encoded(obj)+b"\n")
    sys.stdout.buffer.flush()


def main():
    stream = sys.stdin.buffer
    req = json.loads(stream.readline(8192))
    with closing(Controller(req["path"], req["domain"])) as host:
        owner = Native(Endpoint(host, catalog(req["domain"])), req["worker"])
        book = Ledger(owner, req["shadow"], req["feedback"], approved=req["approved"])
        reply(True)
        while raw := stream.readline(1024):
            msg = json.loads(raw)
            if msg == ["close"]:
                require(not book.pending, "unfinished trial")
                reply(True)
                return
            reply(book.accept(msg))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, PermissionError):
        reply(False)
