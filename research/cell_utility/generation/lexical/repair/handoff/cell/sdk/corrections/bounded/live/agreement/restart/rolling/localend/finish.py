"""No general input. Only the eighth pending one-item local simulation can execute here."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import os
import sqlite3
from struct import error as StructError
from unittest.mock import patch
import zlib

from .....stream import forecast
from ...durable import Refused, open_db
from .. import engine, snapshot
from ..branch.timing import checked, DIRECT
from ..deadline.custody import owner
from ..delta import state, transport
from ..direct import confirm as receipt
from ..direct.confirm import Grant, must
from ..host import storage
from ..sole import authority
from ..writes.instrumentation import Measured, TOTALS

CUTS = ("before_host", "after_host", "before_reader", "after_reader", "before_commit", "after_commit")
SIDES = ("host", "reader", "sender")
K = transport.K


@dataclass(frozen=True)
class Source:
    request: Grant
    predecessor: bytes
    acknowledge: bool
    consume: bool
    admit: bool


def source(scope):
    # Created at provisioning, before first use, retained outside the temporary ledger.
    return Source(Grant(True, scope, 32, b"E", authority.HOST_VERSION, authority.NEW),
                  b"R\x01", True, True, True)


def permitted(original, current):
    must(isinstance(original, Source) and isinstance(current, Source)
         and isinstance(original.request, Grant) and isinstance(current.request, Grant)
         and original.request == current.request and original.predecessor == current.predecessor == b"R\x01"
         and original.acknowledge is current.acknowledge is True, "original and present approval required")
    for item in (original, current):
        grant = item.request
        must(grant.approved is True and type(grant.index) is int and grant.index == 32
             and grant.command == b"E" and type(grant.command) is bytes
             and type(grant.scope) is int and grant.scope > 0
             and grant.version == authority.NEW and grant.host_version == authority.HOST_VERSION,
             "only the fixed simulated E is supported")


def guard(root, original, current):
    permitted(original, current)
    with closing(storage.host_db(root)) as db:
        must(db.execute("SELECT scope FROM meta").fetchall() == [(original.request.scope,)],
             "foreign simulation")
        stored = db.execute("SELECT i FROM last WHERE id=1").fetchone()
    # HEADER also completes partial withdrawal. An absent admission is never treated as new.
    stage = "unseen" if stored == (31,) else "admitted"
    return checked(root, current.request, stage)


class Planned(receipt.Receipt):
    """Capture the exact proposed W without sending or committing an acknowledgement."""

    def rpc(self, op):
        if not self.local_only:
            self.receipt = (16, op, b"K")
        return super().rpc(op)


@contextmanager
def layout():
    with patch.object(snapshot, "VERSION", authority.NEW), patch.object(snapshot, "record", state.record):
        yield


def inspect_locked(root, original, current):
    h = guard(root, original, current)
    with layout(), closing(open_db(root, "sender")) as db, closing(open_db(root, "reader")) as peer:
        must(peer.execute("SELECT id FROM latest").fetchall() == [(1,)], "no reader receipt")
        r, op, response, closed, worker = transport.load(peer, "delta")
        must(not closed, "closed")
        client, i, pending, (base, low, trial) = snapshot.hydrate(db, K, kind=Planned)
        high = snapshot.tail(db, "intents", "i", base)
        a = snapshot.tail(db, "accepted", "seq", low)
        must(pending is None and i == high and a == client.link.seq, "sender progress")
        phase = {(31, 31, 15, 15): "unseen", (32, 31, 15, 15): "admitted",
                 (32, 31, 15, 16): "consumed", (32, 32, 16, 16): "done"}.get((h, i, a, r))
        must(phase is not None, "not a valid synthetic prefix")
        if phase == "done":
            must((base, low, trial) == (32, 16, 8) and worker.stats["events"] == 8, "missing final checkpoint")
            answer, status, _ = receipt.recover(db, peer, current.request, "none")
            must((answer, status) == (b"K", phase), "not committed")
            return phase, None
        if phase not in DIRECT:
            must(original.consume is current.consume is True, "new consumption is not authorized")
            if phase == "unseen":
                must(original.admit is current.admit is True, "new admission is not authorized")
        must((base, low, trial) == (16, 8, 4) and client.total["trials"] == 8
             and client.confirmed == 7 and client.control["events"] == 8 and client.ready
             and not client.flight and client.pending == [((1, 1),)]
             and db.execute("SELECT op,output FROM intents WHERE i=31").fetchone()
             == (original.predecessor, b"K"), "wrong predecessor or pending work")
        if phase != "consumed":
            _, announced = forecast(client.shadow, (1,))
            must(worker.open == [((1,), announced)] and worker.stats["events"] == 7
                 and worker.stats["delivered"] == 7 and client.link.previous[15] == (op, response)
                 and op[:1] == b"M" and worker.kt.last == client.shadow.last
                 and state.columns(worker.kt) == state.columns(client.shadow), "pending state mismatch")
        link = client.link
        link.batch = True
        link.arm(32, b"E", False)
        must(engine.apply(client, b"E") == b"K" and link.stage is not None, "missing end request")
        seq, packet, expected = link.stage
        must((seq, packet[:1], expected) == (16, b"W", b"K"), "wrong end packet")
        if phase == "consumed":
            must((r, op, response) == link.stage, "stored delivery differs")
            receipt.consistent(client, worker, False)
            return phase, None
        return phase, (packet, client, worker)


def cut(name, fault):
    if name == fault:
        os._exit(96)


def charge(logical):
    return dict(logical=logical, transactions=TOTALS["tx"], db_wchar=TOTALS["wchar"], db_syscw=TOTALS["syscw"])


def admit(root, fault):
    TOTALS.clear()
    with closing(Measured(storage.host_db(root))) as db:
        with db:
            db.execute("INSERT OR REPLACE INTO last VALUES (1,32,?,NULL)", (b"E",))
            cut("before_host", fault)
        cut("after_host", fault)
    return charge(1)


def deliver(root, prepared, fault):
    packet, client, model = prepared
    touched = sorted({m for methods, _ in model.open for m in methods})
    reply = engine.receive(model, packet)
    must(reply == b"K" and model.stats["events"] == 8, "no new consumption")
    receipt.consistent(client, model, False)
    fields = transport.changes("delta", packet, model, touched)
    TOTALS.clear()
    with closing(Measured(open_db(root, "reader"))) as db:
        with db:
            transport.update(db, dict(seq=16, request=packet, reply=reply, completed=0, **fields))
            cut("before_reader", fault)
        cut("after_reader", fault)
    return charge(len(packet)+len(reply)+sum(map(len, fields.values())))


def complete(root, original, current, fault="none"):
    with owner(root):
        try:
            phase, prepared = inspect_locked(root, original, current)
            TOTALS.clear()
            costs = {k: charge(0) for k in SIDES}
            if phase == "unseen":
                costs["host"] = admit(root, fault)
            if phase not in DIRECT:
                must(guard(root, original, current) == 32, "no durable approval")
                costs["reader"] = deliver(root, prepared, fault)
            must(guard(root, original, current) == 32, "no durable last E")
            TOTALS.clear()
            with layout(), closing(Measured(open_db(root, "sender"))) as db, closing(open_db(root, "reader")) as peer:
                answer, status, size = receipt.recover(db, peer, current.request, fault)
            must(status == ("done" if phase == "done" else "consumed"), "wrong final stage")
            costs["sender"] = charge(size)
            return answer, phase, costs
        except Refused:
            raise
        except (ValueError, TypeError, KeyError, IndexError, sqlite3.Error, zlib.error, StructError, OverflowError) as exc:
            raise Refused("unavailable or inconsistent inputs") from exc
