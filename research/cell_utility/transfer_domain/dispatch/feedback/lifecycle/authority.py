"""Trusted single-host reference. All external inputs here are public simulations."""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import struct
import subprocess
import time


class Denied(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Denied(reason)


def canonical(x):
    return json.dumps(x, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def key(x):
    return digest(canonical(x))


def empty():
    u = struct.unpack(">Q", struct.pack(">d", 1/6))[0]
    return dict(p=[u]*6, cells=[])


def native(binary, payload, command=None):
    buf = canonical(payload)
    argv = [str(Path(binary).resolve())] + ([command] if command else [])
    r = subprocess.run(argv, input=buf, capture_output=True, timeout=30, check=True)
    return json.loads(r.stdout), len(buf) + len(r.stdout)


def kernel(binary, model, bits, image, labels=None):
    return native(binary, dict(**model, bits=bits, image=image, labels=labels))


def registry(items):
    # Identity includes the registered grant and every parent, not only weights.
    table = {}
    for name, model, parents in items:
        require(type(name) is str and 0 < len(name) < 100 and name not in table, "bad name")
        require(len(set(parents)) == len(parents) and all(p in table for p in parents),
                "missing, cyclic or duplicated parent")
        table[name] = dict(model=key(model), parents=sorted(parents))
    require(table, "empty plan")
    return table


def descendants(plan, roots):
    require(set(roots) <= set(plan), "unknown version")
    result = set(roots)
    while True:
        larger = result | {n for n in plan if set(plan[n]["parents"]) & result}
        if larger == result:
            return result
        result = larger


@dataclass(frozen=True)
class Handle:
    grant: str
    epoch: int
    sequence: int
    pointer: str


SCHEMA = """
CREATE TABLE meta(site TEXT, plan TEXT, boot TEXT, floor INTEGER);
CREATE TABLE head(name TEXT PRIMARY KEY, epoch INTEGER, seq INTEGER, ptr TEXT, retired INTEGER);
CREATE TABLE body(name TEXT PRIMARY KEY, image BLOB);
CREATE TABLE requests(
    op TEXT PRIMARY KEY, name TEXT, base TEXT, query TEXT, result TEXT, until INTEGER,
    status TEXT CHECK(status IN ('pending','done','expired','changed','retired'))
);
CREATE UNIQUE INDEX one_flight ON requests(name) WHERE status='pending';
CREATE TABLE log(n INTEGER PRIMARY KEY, kind TEXT, name TEXT, op TEXT);
"""


def boot():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def abort_at(where, at):
    # Only the fault-injection children use this hook.
    if where == at:
        os._exit(73)


def emit(c, kind, name, op=""):
    return c.execute("INSERT INTO log(kind,name,op) VALUES(?,?,?)", (kind, name, op)).lastrowid


def seal(site, plan, name, epoch, seq, image):
    raw = canonical([site, plan, name, epoch, seq, image])
    return digest(raw), raw


@dataclass(frozen=True)
class Authority:
    path: Path
    site: str
    plan: dict
    binary: Path

    @classmethod
    def create(cls, path, plan, binary):
        require(plan and all(set(v["parents"]) <= set(plan) for v in plan.values()), "bad catalog")
        # Reject cycles even if an external caller built a dict directly.
        ready = set()
        while len(ready) < len(plan):
            nxt = ready | {n for n, v in plan.items() if set(v["parents"]) <= ready}
            require(nxt != ready, "cycle")
            ready = nxt
        self = cls(Path(path).resolve(), secrets.token_hex(16), plan, Path(binary).resolve())
        fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        c = self._open()
        try:
            c.executescript("PRAGMA journal_mode=DELETE; BEGIN IMMEDIATE;" + SCHEMA)
            fingerprint = key(plan)
            c.execute("INSERT INTO meta VALUES(?,?,?,?)",
                      (self.site, fingerprint, boot(), time.monotonic_ns()))
            for name in plan:
                ptr, data = seal(self.site, fingerprint, name, 1, 0, empty())
                c.execute("INSERT INTO head VALUES(?,?,?,?,0)", (name, 1, 0, ptr))
                c.execute("INSERT INTO body VALUES(?,?)", (name, data))
            c.commit()
        finally:
            c.close()
        return self

    def _open(self):
        # Never create a replacement file when an existing site vanishes.
        c = sqlite3.connect(self.path.as_uri()+"?mode=rw", uri=True, isolation_level=None,
                            timeout=10)
        c.execute("PRAGMA synchronous=FULL")
        return c

    @contextmanager
    def transaction(self):
        c = self._open()
        try:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT site,plan,boot,floor FROM meta").fetchall()
            now = time.monotonic_ns()
            require(len(row) == 1 and row[0][:3] == (self.site, key(self.plan), boot()) and
                    row[0][3] <= now, "authority identity or clock")
            c.execute("UPDATE meta SET floor=?", (now,))
            yield c
            c.commit()
        finally:
            c.close()  # Uncommitted writes roll back on exceptions.

    def _state(self, c, name, expected=None):
        require(name in self.plan, "unknown version")
        row = c.execute("SELECT epoch,seq,ptr,retired FROM head WHERE name=?", (name,)).fetchone()
        require(row and row[3] == 0, "retired")
        # Bulk revocation already marks all descendants. Independently check
        # each parent in case an old descendant head and image were reinstated.
        pending = list(self.plan[name]["parents"])
        seen = set()
        while pending:
            parent = pending.pop()
            if parent not in seen:
                seen.add(parent)
                state = c.execute("SELECT retired FROM head WHERE name=?", (parent,)).fetchone()
                require(state == (0,), "inactive ancestor")
                pending.extend(self.plan[parent]["parents"])
        current = Handle(name, *row[:3])
        require(expected is None or current == expected, "changed snapshot")
        data = c.execute("SELECT image FROM body WHERE name=?", (name,)).fetchone()
        require(data and digest(data[0]) == current.pointer, "bad snapshot checksum")
        envelope = json.loads(data[0])
        require(envelope[:5] == [self.site, key(self.plan), name, current.epoch, current.sequence]
                and len(envelope) == 6, "wrong snapshot owner")
        return current, envelope[-1]

    def state(self, name):
        with self.transaction() as c:
            return self._state(c, name)

    def snapshot(self, handle, model):
        require(handle.grant in self.plan and self.plan[handle.grant]["model"] == key(model),
                "wrong model")
        with self.transaction() as c:
            return self._state(c, handle.grant, handle)[1]

    def invalidate(self, name, kind, *, fault=None):
        require(name in self.plan and kind in ("grant", "weights", "rotate"), "bad invalidation")
        roots = [name]
        if kind == "weights":
            roots = [k for k, v in self.plan.items() if v["model"] == self.plan[name]["model"]]
        affected = descendants(self.plan, roots)
        with self.transaction() as c:
            for i, target in enumerate(sorted(affected)):
                row = c.execute("SELECT epoch,retired FROM head WHERE name=?", (target,)).fetchone()
                require(row, "missing version")
                if row[1]:
                    continue  # Revisions cannot revive tombstones.
                epoch = row[0]+1
                status = "changed" if kind == "rotate" else "retired"
                c.execute("UPDATE requests SET status=? WHERE name=? AND status='pending'",
                          (status, target))
                if kind == "rotate":
                    ptr, data = seal(self.site, key(self.plan), target, epoch, 0, empty())
                    c.execute("UPDATE body SET image=? WHERE name=?", (data, target))
                    c.execute("UPDATE head SET epoch=?,seq=0,ptr=? WHERE name=?", (epoch, ptr, target))
                else:
                    c.execute("DELETE FROM body WHERE name=?", (target,))
                    c.execute("UPDATE head SET epoch=?,retired=1,ptr=NULL WHERE name=?", (epoch, target))
                if i == 0:
                    abort_at(fault, "one_child")
            ordinal = emit(c, kind, name)
            abort_at(fault, "before_commit")
        abort_at(fault, "after_commit")
        return ordinal

    def _pending(self, c, h, op, query):
        row = c.execute("SELECT name,base,query,result,until,status FROM requests WHERE op=?",
                        (op,)).fetchone()
        require(row and row[:3] == (h.grant, h.pointer, query) and row[5] == "pending",
                "request not pending or wrong context")
        require(time.monotonic_ns() < row[4], "expired")
        return row[3], row[4]

    def serve(self, h, model, op, bits, *, ttl_ns=30_000_000_000, ready=None):
        require(type(op) is str and 0 < len(op) <= 128 and
                type(ttl_ns) is int and 0 < ttl_ns <= 60_000_000_000, "invalid op or lifetime")
        bits = tuple(bits)
        image = self.snapshot(h, model)
        # No current labels are passed to the numerical service.
        result, size = kernel(self.binary, model, bits, image)
        query = key(bits)
        outcome = key(result["served"])
        if ready:
            ready()
        with self.transaction() as c:
            self._state(c, h.grant, h)
            now = time.monotonic_ns()
            c.execute("UPDATE requests SET status='expired' WHERE name=? AND status='pending' "
                      "AND until<=?", (h.grant, now))
            require(not c.execute("SELECT 1 FROM requests WHERE op=? OR (name=? AND status='pending')",
                                  (op, h.grant)).fetchone(), "duplicate or busy")
            deadline = now + ttl_ns
            c.execute("INSERT INTO requests VALUES(?,?,?,?,?,?,'pending')",
                      (op, h.grant, h.pointer, query, outcome, deadline))
            ordinal = emit(c, "service", h.grant, op)
            require(time.monotonic_ns() < deadline, "expired before admission")
        return dict(result=result, wire=size, deadline=deadline, ordinal=ordinal)

    def feedback(self, h, model, op, bits, labels, *, ready=None, fault=None):
        bits, labels = tuple(bits), tuple(labels)
        query = key(bits)
        image = self.snapshot(h, model)
        with self.transaction() as c:
            self._state(c, h.grant, h)
            original, deadline = self._pending(c, h, op, query)
        result, size = kernel(self.binary, model, bits, image, labels)
        require(key(result["served"]) == original and result["before"] == image["p"],
                "replay does not match")
        pointer, raw = seal(self.site, key(self.plan), h.grant, h.epoch, h.sequence+1, result["image"])
        if ready:
            ready()
        with self.transaction() as c:
            self._state(c, h.grant, h)
            require(self._pending(c, h, op, query) == (original, deadline), "changed admission")
            c.execute("UPDATE body SET image=? WHERE name=?", (raw, h.grant))
            abort_at(fault, "body")
            c.execute("UPDATE head SET seq=seq+1,ptr=? WHERE name=?", (pointer, h.grant))
            c.execute("UPDATE requests SET status='done' WHERE op=?", (op,))
            ordinal = emit(c, "feedback", h.grant, op)
            abort_at(fault, "before_commit")
            require(time.monotonic_ns() < deadline, "expired")
        abort_at(fault, "after_commit")
        return dict(result=result, wire=size, ordinal=ordinal, image_bytes=len(raw))
