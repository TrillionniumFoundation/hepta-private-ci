"""Only the coordinator snapshot, independent release witness, and addressed owner RPC."""
from hashlib import sha256
import fcntl
from pathlib import Path
import socket
import sqlite3
import sys
from time import perf_counter_ns
from types import SimpleNamespace

import numpy as np

from ..hidden_durable import durable as d
from ..hidden_packed import codec as q
from ..hidden_reference import ledger
from ..hidden_shares import shares as s
from . import wire


def leaf(t, m, n, body):
    return sha256(s.PART.pack(t, m, n)+body).digest()


class Cached:
    """Cold boot reconstructs every summary. Later updates replace one cached leaf."""
    def __init__(self, db):
        self.meta = d.admin(db)
        m, sigma, ridge, raw = db.execute("SELECT * FROM basis").fetchone()
        self.metadata = dict(m=m, sigma2=sigma, ridge=ridge)
        self.raw = raw
        self.prefix = sha256(d.canonical(self.metadata).encode()+raw).digest()
        geometry = SimpleNamespace(mapping=SimpleNamespace(cfg=q.Config(m, 12, sigma, .1)), ridge=ridge)
        self.ledger = ledger.Ledger(geometry, True)
        self.parts = {}
        for t, actor, n, packet in db.execute("SELECT * FROM packet ORDER BY task,actor"):
            self.ledger.apply((t, actor), 1, packet, n)
            self.parts[t, actor] = leaf(t, actor, n, packet)
        if len(self.parts) != 118:
            raise ValueError("missing leaf")
        stored = db.execute("SELECT * FROM head").fetchone()
        self.recompute()
        d.require(stored == (self.digest, self.head), "invalid persisted readout")

    def recompute(self):
        self.digest = self.ledger.checksum().hex()
        self.head = self.ledger.solve().astype("<f8").tobytes()
        manifest = b"".join(self.parts[key] for key in sorted(self.parts))
        self.seal = sha256(self.prefix+d.canonical(self.meta).encode()+manifest+
                           self.digest.encode()+self.head).hexdigest()

    def replace(self, db, key, packet, record):
        old, count = self.ledger.packets[key]
        self.ledger.apply(key, -1, old, count)
        self.ledger.apply(key, 1, packet, count-1)
        self.parts[key] = leaf(*key, count-1, packet)
        self.meta = record
        self.recompute()
        cur = db.execute("UPDATE packet SET body=?,n=? WHERE task=? AND actor=?", (packet, count-1, *key))
        d.require(cur.rowcount == 1, "unknown participant")
        db.execute("UPDATE head SET digest=?,model=?", (self.digest, self.head))
        d.put(db, record)


def initialize(model_dir, witness_dir):
    """One trusted conversion of the original full snapshot to incrementally bound leaves."""
    with d.connect(model_dir, "model") as db, d.connect(witness_dir, "gate") as gate:
        info = d.admin(gate)
        d.require(info["version"] == 1 and info["pending"] is None
                  and d.fingerprint(db, "model", {}) == info["digests"]["model"], "bad starting snapshot")
        cached = Cached(db)
        info["digests"]["model"] = cached.seal
        with d.transaction(gate):
            d.put(gate, info)
        state = cached.ledger
        return dict(summary_arrays=state.upper.nbytes+state.right.nbytes+
                    sum(g.nbytes for g, _, _ in state.unweighted.values()),
                    retained_packets=sum(len(v) for v, _ in state.packets.values()),
                    manifest_bytes=32*len(cached.parts), centers=len(cached.raw), head=len(cached.head))


class Service:
    def __init__(self, model, witness, route):
        self.root, self.witness, self.route = model, witness, route
        self.peers, self.cached = {}, None

    def close(self):
        for peer in self.peers.values():
            peer.close()

    def owner(self, actor):
        if actor not in self.peers:
            peer = wire.Peer("participant", self.route/str(actor), actor)
            self.peers[actor] = peer
            reply, _, amount = peer.request(dict(self.cached.metadata, operation="install",
                                                 basis=self.info["basis"]), self.cached.raw)
            self.stats["internal_bytes"] += amount
            self.stats["started"] += 1
            d.require(reply["status"] == "loaded", "owner not ready")
        return self.peers[actor]

    def contact(self, ticket, operation, fault):
        actor = ticket["owner"]
        peer = self.owner(actor)
        name = "local"+str(actor)
        old, count = self.cached.ledger.packets[ticket["task"], actor]
        event = dict(operation=operation, request=ticket, fault=fault,
                     expected=self.info["digests"][name], n=count, domain=old[0])
        self.stats["calls"] += 1
        try:
            reply, packet, amount = peer.request(event)
        except EOFError:
            self.stats["owner_exit"] = self.peers.pop(actor).close()
            raise PermissionError("owner unavailable") from None
        self.stats["internal_bytes"] += amount
        d.require(reply["status"] == ("eligible" if operation == "prepare" else "changed"), "unavailable")
        self.stats["scanned"] += reply["scanned"]
        self.stats["decoded"] += reply.get("decoded", 0)
        return reply, packet

    def load(self, db):
        # One coordinator owns the writable model directory. Detect other file modifications.
        identity = self.file_id()
        if self.cached is None or identity != self.identity:
            self.cached = Cached(db)
            self.identity = identity
            self.stats["decoded_packets"] += len(self.cached.parts)
        return d.position(db, self.info["digests"]["model"], self.cached.seal, self.info["pending"])

    def file_id(self):
        info = (self.root/"model.db").stat()
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns

    def prepare(self, gate, call, fault):
        ticket = call["request"]
        d.require(set(ticket) == {"id", "owner", "task", "ordinal", "bits", "basis", "version"}
                  and isinstance(ticket["id"], str) and 1 <= len(ticket["id"]) <= 64
                  and all(type(ticket[k]) is int for k in ("owner", "task", "ordinal", "bits", "version"))
                  and type(call["actor"]) is int and call["actor"] == ticket["owner"]
                  and call["actor"] in range(4), "misbound request")
        found = gate.execute("SELECT digest,version FROM receipt WHERE event=?", (ticket["id"],)).fetchone()
        if found:
            d.require(found[0] == d.key(ticket), "event identifier reused")
            return found[1]
        d.require(all(ticket[k] == self.info[k] for k in ("basis", "version", "bits")), "stale request")
        if self.info["pending"]:
            d.require(ticket == self.info["pending"], "pending")
            return None
        self.contact(ticket, "prepare", 0)
        with d.transaction(gate):
            self.info["pending"] = ticket
            d.put(gate, self.info)
            d.crash(1, fault)
        d.crash(2, fault)
        return None

    def finish(self, gate, db, position, fault):
        ticket = self.info["pending"]
        version = self.info["version"]+1
        if position == "old":
            reply, packet = self.contact(ticket, "apply", fault)
            record = dict(previous=self.cached.seal, claim=ticket["id"], version=version,
                          owner_digest=reply["digest"])
            try:
                with d.transaction(db):
                    self.cached.replace(db, (ticket["task"], ticket["owner"]), packet, record)
                    self.stats["decoded_packets"] += 2
                    d.crash(5, fault)
                self.identity = self.file_id()
            except BaseException:
                self.cached = None
                raise
            d.crash(6, fault)
        self.info["digests"]["model"] = self.cached.seal
        self.info["digests"]["local"+str(ticket["owner"])] = self.cached.meta["owner_digest"]
        with d.transaction(gate):
            self.info.update(version=version, pending=None)
            gate.execute("INSERT INTO receipt VALUES(?,?,?)", (ticket["id"], d.key(ticket), version))
            d.put(gate, self.info)
            d.crash(7, fault)
        d.crash(8, fault)
        return dict(status="published", version=version), b""

    def handle(self, call):
        op, fault = call["operation"], call.get("fault", 0)
        with (self.witness/"writer.lock").open("rb") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            with d.connect(self.witness, "gate") as gate, d.connect(self.root, "model") as db:
                self.info = d.admin(gate)
                if op in ("read", "warm"):
                    d.require(not self.info["pending"] and call["version"] == self.info["version"]
                              and call["basis"] == self.info["basis"], "outdated")
                position = self.load(db)
                if op == "warm":
                    for actor in range(4):
                        self.owner(actor)
                    return dict(status="warmed"), b""
                if op == "read":
                    return dict(status="ready", version=self.info["version"],
                                digest=self.cached.digest), self.cached.head
                if op == "submit":
                    previous = self.prepare(gate, call, fault)
                    if previous is not None:
                        return dict(status="duplicate", version=previous), b""
                elif op != "recover":
                    raise ValueError("unknown request")
                if self.info["pending"] is None:
                    return dict(status="idle", version=self.info["version"]), b""
                return self.finish(gate, db, position, fault)


def run(fd, *paths):
    server = Service(*paths)
    try:
        with socket.socket(fileno=fd) as channel:
            while True:
                try:
                    doc, payload, _ = wire.receive(channel)
                except EOFError:
                    return
                server.stats = dict(scanned=0, decoded=0, decoded_packets=0, calls=0, started=0,
                                    internal_bytes=0)
                mark = perf_counter_ns()
                try:
                    d.require(not payload, "unexpected data")
                    answer, body = server.handle(doc)
                except (PermissionError, OSError, sqlite3.DatabaseError, KeyError, ValueError, TypeError):
                    answer, body = dict(status="blocked"), b""
                response = dict(answer, **server.stats, ms=(perf_counter_ns()-mark)/1e6)
                wire.send(channel, response, body)
    finally:
        server.close()


if __name__ == "__main__":
    run(int(sys.argv[1]), *map(Path, sys.argv[2:]))
