"""An explicit simulation grant for the last E. No general replay or new admissions here."""
from contextlib import closing
from dataclasses import dataclass
import sqlite3
import zlib
from unittest.mock import patch

from ...durable import Refused, open_db
from .. import engine, snapshot
from ..combine import sender
from ..deadline.custody import owner
from ..delta import state, transport
from ..host import storage
from ..sole import authority
from ..startup import start
from ..writes.instrumentation import TOTALS, Measured

HEADER = start.header
K = transport.K


@dataclass(frozen=True)
class Grant:
    approved: bool
    scope: int
    index: int
    command: bytes
    host_version: str
    version: str


def must(ok, message):
    if not ok:
        raise Refused(message)


def admission(root, grant):
    """Called while holding custody, before any journal replay or worker launch."""
    must(isinstance(grant, Grant) and grant.approved is True and type(grant.scope) is int
         and type(grant.index) is int and grant.index > 0 and type(grant.command) is bytes
         and grant.command == b"E" and grant.version == authority.NEW
         and grant.host_version == authority.HOST_VERSION, "explicit current E grant required")
    with closing(storage.host_db(root)) as db:
        rows = db.execute("SELECT scope FROM meta").fetchall()
        must(rows == [(grant.scope,)], "unrecognized stream")
    index = HEADER(root)  # Also completes an interrupted withdrawal before refusing.
    must(index == grant.index, "wrong index")
    with closing(storage.host_db(root)) as db:
        request = db.execute("SELECT id,i,op,result FROM last").fetchall()
        must(request == [(1, index, grant.command, None)], "host has no such original")
        must(db.execute("SELECT * FROM meta").fetchall() == [(grant.scope, grant.host_version, 0)],
             "inconsistent host authority")
    for side in ("sender", "reader"):
        with closing(open_db(root, side)) as db:
            must(db.execute("SELECT side,scope,version,disabled FROM meta").fetchall()
                 == [(side, grant.scope, grant.version, 0)], "inconsistent peer authority")
    return index


class Receipt(authority.Authorized):
    """During hydration reuse local confirmations. After that there is no IPC endpoint."""

    def rpc(self, op):
        if self.local_only:
            return super().rpc(op)
        must(self.stage is None and op[:1] == b"W" and self.receipt == (self.seq+1, op, b"K"),
             "does not reproduce the exact committed packet and receipt")
        self.stage = self.receipt
        self.seq += 1
        return self.receipt[2]


def consistent(client, reader, checkpoint):
    must(not (client.closed or client.ready or reader.open or client.pending or client.labels
              or client.masses or client.flight or client.batches), "unresolved work")
    must(client.confirmed == client.control["events"] == reader.stats["events"]
         and all(reader.stats[k] == v for k, v in client.control.items())
         and sum(client.waits.values()) == client.confirmed, "consumption disagrees")
    must(reader.stats["live_wrong"] == reader.stats["actual_wrong"] and not reader.stats["changed"],
         "prediction mismatch")
    must(state.columns(client.kt) == state.columns(client.shadow) == state.columns(reader.kt),
         "model disagreement")
    # A checkpoint prunes the last-trial context. It is reset at B and at the next first M.
    if not checkpoint and not client.first:
        must(client.kt.last == client.shadow.last == reader.kt.last, "history disagreement")


def recover(db, peer, grant, fault):
    must(peer.execute("SELECT id FROM latest").fetchall() == [(1,)], "last receipt missing")
    seq, request, reply, closed, worker = transport.load(peer, "delta")
    must(not closed and not worker.open, "not at trial end")
    client, known, pending, (base, start_seq, _) = snapshot.hydrate(db, K, kind=Receipt)
    link = client.link
    high = snapshot.tail(db, "intents", "i", base)
    ack = snapshot.tail(db, "accepted", "seq", start_seq)
    must(pending is None and known == high and ack == link.seq, "incomplete admission or subcommand")
    gap = grant.index-known, seq-ack
    if gap == (0, 0):
        if known == base:
            _, _, _, body = snapshot.record(db, K)
            must(body and body["op"] == "E", "missing checkpoint answer")
            result = body["reply"].encode("ascii")
        else:
            original, result = db.execute("SELECT op,output FROM intents WHERE i=?", (known,)).fetchone()
            must(original == grant.command, "not the same input")
        if seq:
            must(request[:1] == b"W" and reply == b"K", "no delivery receipt")
        if seq > start_seq:
            must((request, reply) == link.previous[seq], "wrong latest receipt")
        consistent(client, worker, known == base)
        must(result == b"K", "not confirmed")
        return result, "done", 0
    must(gap == (1, 1) and client.ready and client.pending and worker.stats["events"] > client.confirmed,
         "no unique delivery to finalize")
    link.receipt = seq, request, reply
    link.batch = True
    apply = engine.apply

    def checked(model, op):
        result = apply(model, op)
        must(result == b"K" and link.stage == link.receipt and link.seq == seq, "missing unique receipt")
        consistent(model, worker, False)
        return result

    # Use the same transaction as the live sender, after all cross-checks in checked().
    with patch.object(engine, "apply", checked):
        result, _, size = sender.command(client, base, grant.index, grant.command, None, K, fault)
    return result, "consumed", len(request)+len(reply)+len(grant.command)+len(result)+size


def confirm(root, grant, fault="none"):
    """Single-threaded local supervisor. A refusal never delegates or performs a new delivery."""
    with owner(root):
        try:
            admission(root, grant)
            TOTALS.clear()
            with closing(Measured(open_db(root, "sender"))) as db, closing(open_db(root, "reader")) as peer, \
                    patch.object(snapshot, "VERSION", authority.NEW), patch.object(snapshot, "record", state.record):
                result, phase, logical = recover(db, peer, grant, fault)
            return result, phase, dict(logical=logical, transactions=TOTALS["tx"],
                                       db_wchar=TOTALS["wchar"], db_syscw=TOTALS["syscw"])
        except Refused:
            raise
        except (ValueError, TypeError, KeyError, IndexError, sqlite3.Error, zlib.error, OverflowError) as exc:
            raise Refused("incomplete or inconsistent records") from exc
