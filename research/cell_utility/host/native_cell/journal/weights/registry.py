"""Single-owner version selection. Reading a published head never needs the vote column."""
from secrets import token_hex

from host import LEARN, SHADOW
from prefix import root
from stream_owner import require, opaque
from ..bridge import one_vote
from ..execute import search
from .codec import Bundle, COLD, Stamp, pack


class Registry:
    def __init__(self, owner, program, *, create=False):
        self.owner, self.program, self.db = owner, program, owner.db
        if create:
            with owner.host._transaction():
                self.db.execute("CREATE TABLE scope_weight(id TEXT PRIMARY KEY, purpose TEXT,"
                                " slot INTEGER, binary TEXT, nonce TEXT)")
                self.db.execute("CREATE TABLE published(k INTEGER PRIMARY KEY CHECK(k=1),"
                                " generation INTEGER, source TEXT, raw BLOB, manifest TEXT, pin TEXT)")
                self.db.execute("CREATE TRIGGER retire AFTER DELETE ON cell_counts BEGIN "
                                "DELETE FROM published; END")
                self.db.execute("CREATE TRIGGER unlink AFTER DELETE ON cell_approval BEGIN "
                                "DELETE FROM scope_weight WHERE id=OLD.id; END")

    def allow(self, purpose, slot, *, approved=False):
        require(approved is True and type(slot) is int and
                ((purpose == LEARN and 1 <= slot <= 3) or (purpose == SHADOW and slot == 0)),
                "explicit weight scope")
        grant = self.owner.allow(purpose, approved=approved)
        with self.owner.host._transaction():
            self.owner._authorize(grant, purpose)
            self.db.execute("INSERT INTO scope_weight VALUES(?,?,?,?,?)",
                            (opaque(grant[2]), purpose, slot, self.program.code, token_hex(32)))
        return grant

    def _authorize(self, grant, purpose):
        self.owner._authorize(grant, purpose)
        row = self.db.execute("SELECT slot FROM scope_weight WHERE id=? AND purpose=? AND binary=?",
                              (opaque(grant[2]), purpose, self.program.code)).fetchone()
        if not row:
            raise PermissionError("no weight permit")
        return row[0]

    def context(self, teacher):
        with self.owner.host._transaction():
            return self._authorize(teacher, LEARN)

    def _stamp(self, reader):
        self._authorize(reader, SHADOW)
        # No label, count vector or activation enters the serving query.
        keys = self.db.execute(
            "SELECT w.slot,w.nonce,c.unit FROM cell_counts c JOIN cell_approval a ON c.lease=a.lease "
            "JOIN scope_weight w ON a.id=w.id WHERE w.purpose=? AND w.binary=? ORDER BY c.rowid",
            (LEARN, self.program.code)).fetchall()
        if len(keys) != self.db.execute("SELECT count(*) FROM cell_counts").fetchone()[0]:
            raise PermissionError("unapproved source")
        require(len({k[0] for k in keys}) == len(keys) <= 3, "one unit per training slot")
        return Stamp(1+self.owner._epoch(), self._source(keys)), keys

    def _source(self, keys):
        return root(["HMCELL3-local-read-v1", self.owner._generation(), self.program.code, keys])

    def _bundle(self):
        row = self.db.execute("SELECT generation,source,raw,manifest,pin FROM published").fetchone()
        return None if row is None else Bundle(Stamp(*row[:2]), *row[2:])

    def current(self, reader, expected=None):
        with self.owner.host._transaction():
            stamp, _ = self._stamp(reader)
            saved = self._bundle()
            require(saved is not None and saved.stamp == stamp
                    and saved == pack(stamp, saved.weights)
                    and (expected is None or saved == expected), "inactive weight version")
            return saved

    def training(self, reader):
        with self.owner.host._transaction():
            stamp, keys = self._stamp(reader)
            raw = self.db.execute("SELECT counts FROM cell_counts ORDER BY rowid").fetchall()
            signs = [(key[0], 1 if one_vote(c[0]) == "D" else -1)
                     for key, c in zip(keys, raw, strict=True)]
            return stamp, keys, signs, self._bundle()

    def publish(self, reader, *, incremental=False, barrier=None):
        stamp, keys, signs, previous = self.training(reader)
        if incremental:
            expected = Stamp(stamp.generation-1, self._source(keys[:-1]))
            require(signs and previous and previous.stamp == expected
                    and previous == pack(expected, previous.weights), "missing exact predecessor")
            raw = self.program.edit(previous.weights, signs[-1:], protect=True, group="edit")
        elif signs:
            raw = self.program.edit(COLD, signs, protect=True, group="rebuild")
        else:
            raw = COLD
        candidate = pack(stamp, raw)
        known = dict(signs)
        for i in range(4):
            predicted = self.program.read(candidate, i, group="validate")
            require(predicted == ("D" if known.get(i) == 1 else "S"), "retention failure")
        if barrier:
            barrier()
        with self.owner.host._transaction():
            require(self._stamp(reader)[0] == stamp and self._bundle() == previous,
                    "obsolete installation")
            self.db.execute("INSERT OR REPLACE INTO published VALUES(1,?,?,?,?,?)",
                            (stamp.generation, stamp.source, raw, candidate.manifest, candidate.pin))
        return candidate

    def decide(self, reader, published, context, *, barrier=None):
        self.current(reader, published)
        choice = self.program.read(published, context, group="read")
        if barrier:
            barrier()
        self.current(reader, published)
        return choice

    def claim(self, reader, published, task):
        with self.owner.host._transaction():
            require(self._stamp(reader)[0] == published.stamp and self._bundle() == published,
                    "not the active model")
            require(self.db.execute("INSERT OR IGNORE INTO claimed VALUES(?)",
                                    (opaque(task),)).rowcount == 1, "duplicate task")


async def serve(registry, reader, published, task, market, choice, *, approved=False):
    require(approved is True and choice in ("S", "D"), "explicit synthetic action")
    registry.claim(reader, published, task)

    class Guard:
        def probe(self, option):
            registry.current(reader, published)
            return market.probe(option)

    order = ("S", "D") if choice == "S" else ("D", "S")
    return await search(Guard(), order, approved=approved)
