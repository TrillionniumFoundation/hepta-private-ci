"""Serial local source ledger. No archived payloads or predecessor-root chain."""
from pathlib import Path
import sqlite3
from struct import pack

from .codec import ACK, SIZE, SLOTS, Context, digest


def connect(path):
    connection = sqlite3.connect(path, isolation_level=None)
    connection.execute("PRAGMA journal_mode=DELETE")
    connection.execute("PRAGMA synchronous=FULL")
    connection.execute("PRAGMA secure_delete=ON")
    connection.execute("PRAGMA cache_size=32")
    connection.execute("PRAGMA temp_store=MEMORY")
    return connection


def root(ctx, revision, base_digest, total_blob, records):
    state = ctx.header(ctx.mode, 0, revision)+base_digest+digest(total_blob)
    for slot, (retired, tag) in sorted(records.items()):
        state += pack("<HH", slot, retired)+(bytes(32) if retired else tag)
    return digest(state)


def create(path, ctx, anchor):
    path = Path(path)
    path.touch(mode=0o600, exist_ok=False)
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE context (version BLOB, mode BLOB, d INT, k INT, n INT, base BLOB)")
        db.execute("CREATE TABLE state (revision INT, root BLOB, total BLOB)")
        db.execute("CREATE TABLE slots (slot INTEGER PRIMARY KEY, retired INT, tag BLOB)")
        db.execute("CREATE TABLE active (slot INTEGER PRIMARY KEY, body BLOB)")
        base = anchor.checked(ctx, ctx.base).encode()
        db.execute("INSERT INTO context VALUES(?,?,?,?,?,?)",
                   (ctx.version, ctx.mode, ctx.d, ctx.k, ctx.base, base))
        identity = root(ctx, 0, digest(base), base, {})
        db.execute("INSERT INTO state VALUES(?,?,?)", (0, identity, base))
        db.commit()
        return ACK.pack(0, identity)
    finally:
        db.close()


def singleton(db, query):
    values = db.execute(query).fetchall()
    if len(values) != 1:
        raise ValueError("unexpected singleton state")
    return values[0]


class Ledger:
    def __init__(self, path, expected=None):
        if not Path(path).is_file():
            raise ValueError("missing ledger")
        self.db = connect(path)
        try:
            self.db.execute("BEGIN")
            self._recover()
            if expected is not None and self.receipt != expected:
                raise ValueError("checkpoint mismatch")
            self.db.commit()
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def _recover(self):
        version, mode, d, k, n, base = singleton(self.db, "SELECT * FROM context")
        revision, stamp, blob = singleton(self.db, "SELECT * FROM state")
        ctx = self.ctx = Context(version, mode, d, k, n)
        self.base_digest = digest(base)
        records = {slot: (when, tag) for slot, when, tag in self.db.execute("SELECT * FROM slots")}
        retired = set()
        for slot, (when, tag) in records.items():
            if not 0 <= slot < SLOTS or not 0 <= when <= revision:
                raise ValueError("invalid slot or retirement")
            if when:
                if tag is not None or when in retired:
                    raise ValueError("residual source checksum or duplicate retirement")
                retired.add(when)
            elif not isinstance(tag, bytes) or len(tag) != 32:
                raise ValueError("missing active receipt")
        if (revision != len(records)+len(retired)
                or stamp != root(ctx, revision, self.base_digest, blob, records)):
            raise ValueError("inconsistent checkpoint")
        rebuilt = ctx.counts(base, n)
        epochs = retired.copy()
        current = set()
        for slot, body in self.db.execute("SELECT * FROM active"):
            if slot not in records or records[slot][0]:
                raise ValueError("orphan contribution")
            source, epoch, value = ctx.decode(body+records[slot][1])
            if source != slot or value is None or epoch >= revision or epoch+1 in epochs:
                raise ValueError("invalid source stamp")
            current.add(slot)
            epochs.add(epoch+1)
            rebuilt = rebuilt.combine(value, 1)
        if current != {s for s, (when, _) in records.items() if not when}:
            raise ValueError("missing contribution")
        total = ctx.counts(blob, n+SIZE*len(current))
        if not rebuilt.equal(total):
            raise ValueError("ledger does not match total")
        self.revision, self.stamp, self.total, self.records = revision, stamp, total, records

    @property
    def receipt(self):
        return ACK.pack(self.revision, self.stamp)

    def check(self, expected):
        if expected != self.receipt or singleton(self.db, "SELECT revision, root FROM state") != (
                self.revision, self.stamp):
            raise ValueError("stale state")

    def apply(self, packet, hook=None):
        """An immediate repeat of the last successful drop returns its current receipt."""
        slot, epoch, contribution = self.ctx.decode(packet)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.check(self.receipt)
            if (contribution is None and epoch+1 == self.revision
                    and self.records.get(slot) == (self.revision, None)):
                self.db.rollback()
                return self.receipt
            if epoch != self.revision:
                raise ValueError("stale command")
            records = self.records.copy()
            revision = self.revision+1
            if contribution is None:
                if slot not in records or records[slot][0]:
                    raise ValueError("source not active")
                content = self.db.execute("SELECT body FROM active WHERE slot=?", (slot,)).fetchone()
                if content is None:
                    raise ValueError("missing active body")
                old_slot, _, old = self.ctx.decode(content[0]+records[slot][1])
                if old_slot != slot or old is None:
                    raise ValueError("wrong source")
                updated = self.total.combine(old, -1)
                self.db.execute("DELETE FROM active WHERE slot=?", (slot,))
                self.db.execute("UPDATE slots SET retired=?, tag=NULL WHERE slot=?", (revision, slot))
                records[slot] = revision, None
            else:
                if slot in records:
                    raise ValueError("duplicate or withdrawn source")
                updated = self.total.combine(contribution, 1)
                records[slot] = 0, packet[-32:]
                self.db.execute("INSERT INTO slots VALUES(?,?,?)", (slot, 0, packet[-32:]))
                self.db.execute("INSERT INTO active VALUES(?,?)", (slot, packet[:-32]))
            count = sum(not when for when, _ in records.values())
            blob = updated.checked(self.ctx, self.ctx.base+SIZE*count).encode()
            stamp = root(self.ctx, revision, self.base_digest, blob, records)
            self.db.execute("UPDATE state SET revision=?, root=?, total=?", (revision, stamp, blob))
            if hook is not None:
                hook("before")
            self.db.commit()
            if hook is not None:
                hook("after")
            self.revision, self.stamp, self.total, self.records = revision, stamp, updated, records
            return self.receipt
        except BaseException:
            if self.db.in_transaction:
                self.db.rollback()
            raise
