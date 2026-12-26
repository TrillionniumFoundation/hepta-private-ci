"""Single-process research ledger for either proposed order, with per-run opt in."""
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from secrets import token_hex
from time import perf_counter_ns as clock

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import CATALOG
from host.native_cell.owner import Native
from host.native_cell.utility.replay import enroll
from prefix import encoded, root
from stream_owner import opaque, require
from ......bridge import METHOD, one_vote
from ......execute import search
from .....codec import Stamp, digest
from ..model import forward
from ..port import pack
from .policy import Policy, TEST


@dataclass(frozen=True)
class Snapshot:
    bundle: object
    count: int


class Ledger(Native):
    def __init__(self, host, worker, binary, mode, *, approved=False):
        require(approved is True, "offline fixture grant")
        super().__init__(Endpoint(host, {**CATALOG, METHOD: METHOD}), worker)
        self.binary = Path(binary)
        self.identity = digest(self.binary.read_bytes())
        self.purpose = root(["online-order-length-v1", self.identity, self.policy,
                             mode, token_hex(32)])
        self.mode = mode
        self.meter = Counter()
        self.grants = {}
        self.pin = None
        self.reader = enroll(self, SHADOW)
        with self.host._transaction():
            self.db.execute("CREATE TABLE claim(task TEXT PRIMARY KEY, done INTEGER NOT NULL)")
            self.db.execute("CREATE TABLE entry(task TEXT UNIQUE, owner TEXT UNIQUE, "
                            "consent TEXT UNIQUE, slot INTEGER, first INTEGER, role TEXT, use TEXT)")
            self.db.execute("CREATE TRIGGER erase AFTER DELETE ON cell_approval BEGIN "
                            "DELETE FROM entry WHERE consent=OLD.id; END")

    def _run(self, op, payload):
        require(op == "Learn" and payload in ([1, 0], [1, 1, 0]), "expected SDK structure")
        start = clock()
        reply = super()._run(op, payload)
        self.meter.update(feedback_n=1, feedback_ns=clock()-start,
                          sent=len(encoded({op: payload})), received=len(encoded(reply)))
        return reply

    def _valid(self, snapshot=None):
        self._authorize(self.reader, SHADOW)
        if snapshot is not None:
            require(snapshot.bundle.stamp.generation == 1+self._epoch()
                    and self.pin == snapshot.bundle.pin, "retired readout")
        for grant in self.grants.values():
            self._authorize(grant, LEARN)

    def check(self, snapshot):
        with self.host._transaction():
            self._valid(snapshot)

    def _rows(self):
        rows = self.db.execute(
            "SELECT e.task,e.slot,e.first,c.counts,c.unit,e.use,e.role "
            "FROM entry e JOIN claim a ON a.task=e.task JOIN cell_counts c ON c.lease=e.owner "
            "WHERE a.done=1 ORDER BY c.rowid").fetchall()
        data = []
        for task, x, first, raw, _, purpose, role in rows:
            require(task in self.grants and purpose == self.purpose
                    and (role == "service") == (x in TEST), "unapproved support")
            # one_vote decodes one versus two SDK calls only. For D-first the
            # action bit is reversed; no S-first policy is assumed here.
            data.append((x, first ^ int(one_vote(raw) == "D")))
        return data, [row[4] for row in rows]

    def compile(self):
        with self.host._transaction():
            self._valid()
            data, units = self._rows()
            epoch = self._epoch()
        require(digest(self.binary.read_bytes()) == self.identity, "worker changed")
        model = Policy(self.mode, data)
        stamp = Stamp(epoch+1, root([self.purpose, epoch, units, data]))
        bundle = pack(stamp, model.weights())
        with self.host._transaction():
            self._valid()
            require(self._epoch() == epoch, "stale during compilation")
            self.pin = bundle.pin
        return Snapshot(bundle, len(data))

    def retract(self, task):
        key = opaque(task)
        grant = self.grants[key]
        require(self.revoke(grant[2]) == 1, "withdraw once")
        del self.grants[key]
        self.pin = None
        with self.host._transaction():
            require(self.db.execute("SELECT 1 FROM entry WHERE task=?", (key,)).fetchone()
                    is None, "unpurged registration")
            require(self.db.execute("SELECT done FROM claim WHERE task=?", (key,)).fetchone()
                    == (1,), "already served")

    async def execute(self, role, slot, first, task, market, *, approved=False, observe=False,
                      snapshot=None):
        require(approved is True and type(observe) is bool and first in (0, 1)
                and type(slot) is int and 0 <= slot < 64, "explicit sequential service")
        require((role == "service" and slot in TEST and snapshot is not None) or
                (role == "lesson" and slot not in TEST and first == 0
                 and observe and snapshot is None), "phase or approval")
        key = opaque(task)
        with self.host._transaction():
            self._valid(snapshot)
            if snapshot is not None:
                require(first == int(forward(snapshot.bundle.weights, slot) >= 0), "order mismatch")
            require(not self.db.execute("SELECT 1 FROM claim WHERE task=?", (key,)).fetchone(),
                    "task already reserved")
            self.db.execute("INSERT INTO claim VALUES(?,0)", (key,))
        if observe:
            grant = enroll(self, LEARN)
            with self.host._transaction():
                self._valid(snapshot)
                self._authorize(grant, LEARN)
                self.db.execute("INSERT INTO entry VALUES(?,?,?,?,?,?,?)",
                                (key, opaque(grant[1]), opaque(grant[2]), slot,
                                 first, role, self.purpose))
            self.grants[key] = grant

        order = ("D", "S") if first else ("S", "D")
        ledger = self
        attempted = []

        class Gate:
            def probe(self, name):
                with ledger.host._transaction():
                    ledger._valid(snapshot)
                require(len(attempted) < 2 and name == order[len(attempted)], "changed order")
                attempted.append(name)
                value = market.probe(name)
                require(value in ("E", "Y") and (len(attempted) == 1 or value == "Y"),
                        "missing terminal")
                return value

        def record(agent):
            return self.start(grant[0], task, 0, agent, learn=grant[1], approval=grant[2])

        result = await search(Gate(), order, record if observe else None, approved=True)
        require(result in ("Y", "EY") and len(attempted) == len(result), "completed SDK only")
        with self.host._transaction():
            self._valid()
            require(self.db.execute("UPDATE claim SET done=1 WHERE task=? AND done=0",
                                    (key,)).rowcount == 1, "duplicate completion")
            if observe:
                data, _ = self._rows()
                require(data[-1] == (slot, first ^ (len(result)-1)), "terminal alignment")
                return len(result), data[-1][1]
            return len(result), None


@contextmanager
def opened(directory, worker, binary, mode):
    with closing(Controller(directory/"service.sqlite", "airline", create=True)) as host:
        yield Ledger(host, worker, binary, mode, approved=True)
