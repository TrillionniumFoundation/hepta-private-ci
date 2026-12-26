"""Exclusive host with explicit simulated approval for this structural experiment."""
from secrets import token_hex

from host import LEARN, SHADOW
from prefix import root
from stream_owner import opaque, require
from ....bridge import one_vote
from ....execute import search, teach
from ...codec import Stamp, digest

PAIR = ("S", "D")


class Host:
    def __init__(self, owner, binary, n, *, approved=False):
        require(approved is True, "cross-condition approval")
        self.n = n
        self.owner = owner
        self.binary = binary
        self.code = digest(binary.read_bytes())
        self.reader = owner.allow(SHADOW, approved=True)
        self.teachers = {}
        self.stamp = None
        self.pins = {}
        with owner.host._transaction():
            owner.db.execute("CREATE TABLE cross_input(lease TEXT PRIMARY KEY,"
                             " slot INTEGER UNIQUE, approved TEXT UNIQUE)")

    async def lesson(self, x, market, *, approved=False):
        require(approved is True and self.stamp is None and 0 <= x < 1 << self.n and
                x.bit_count() in (0, 1, 2, self.n), "approval before teaching")
        grant = self.owner.allow(LEARN, approved=True)
        with self.owner.host._transaction():
            self.owner._authorize(grant, LEARN)
            self.owner.db.execute("INSERT INTO cross_input VALUES(?,?,?)",
                                  (opaque(grant[1]), x, opaque(grant[2])))
        self.teachers[x] = grant
        await teach(self.owner, grant, market, PAIR, token_hex(32), approved=True)
        with self.owner.host._transaction():
            self.owner._authorize(self.reader, SHADOW)
            self.owner._authorize(grant, LEARN)
            [(seen, raw)] = self.owner.db.execute(
                "SELECT i.slot,c.counts FROM cell_counts c JOIN cross_input i ON c.lease=i.lease "
                "WHERE i.approved=?", (opaque(grant[2]),))
            require(seen == x, "registered teaching condition")
            return seen, 1 if one_vote(raw) == "D" else -1

    def freeze(self):
        require(self.stamp is None and 1 <= len(self.teachers) <= 8, "complete support")
        with self.owner.host._transaction():
            self.owner._authorize(self.reader, SHADOW)
            for grant in self.teachers.values():
                self.owner._authorize(grant, LEARN)
            rows = self.owner.db.execute(
                "SELECT i.slot,c.unit FROM cell_counts c JOIN cross_input i ON c.lease=i.lease "
                "ORDER BY c.rowid").fetchall()
            require([x for x, _ in rows] == list(self.teachers), "same order")
            self.stamp = Stamp(1+self.owner._epoch(), root(["active-v1", self.code,
                                                 self.owner._generation(), rows]))

    def _valid(self):
        self.owner._authorize(self.reader, SHADOW)
        require(self.stamp and self.stamp.generation == self.owner._epoch()+1,
                "withdrawn or changed teacher")

    def issue(self, arm, bundle):
        with self.owner.host._transaction():
            self._valid()
            require(arm not in self.pins and self.stamp == bundle.stamp, "binding")
            self.pins[arm] = bundle.pin

    def check(self, arm=None, bundle=None):
        with self.owner.host._transaction():
            self._valid()
            if arm:
                require(self.pins.get(arm) == bundle.pin and self.stamp == bundle.stamp,
                        "wrong model")

    async def serve(self, x, action, task, market, *, approved=False):
        require(approved is True and x not in self.teachers and 3 <= x.bit_count() < self.n
                and action in (-1, 1), "new combination only")
        with self.owner.host._transaction():
            self._valid()
            require(self.owner.db.execute("INSERT OR IGNORE INTO claimed VALUES(?)",
                                          (opaque(task),)).rowcount == 1, "already used")
        host = self

        class Guard:
            def probe(self, option):
                host.check()
                return market.probe(option)

        ordered = PAIR if action == -1 else PAIR[::-1]
        result = await search(Guard(), ordered, approved=approved)
        require(result.endswith("Y") and market.actual[0] == ordered[0], "terminal and first call")
        return len(result)
