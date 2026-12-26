"""Host-backed admissions. Recovery inspects host progress, never imports a pending operation."""
from contextlib import contextmanager
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from .....stream import require
from ...durable import SIDES, Refused, open_db, restore, inspect
from .. import engine, snapshot
from ..delta import state, transport
from ..combine import sender
from ..host import storage, client
from ..writes.instrumentation import process

MODES = ("duplicate", "sole")
NEW = state.VERSION["delta"].removesuffix("delta1")+"sole01"
HOST_VERSION = "upstream-v2/sole"
HOST = {"input": HOST_VERSION}
CUTS = (*client.LOWER_CUTS, "first_ack")
ORIGINAL = sender.metered


class Authorized(sender.Link):
    def arm(self, index, op, pending):
        require(self.batch and not pending, "this sender has no local pending records")
        # Already protected by the upstream commit, before the first child message.
        super().arm(index, op, True)
        self.materialized = False

    def protect(self):
        # Called by the final transaction. The acknowledgement and output follow in this transaction.
        require(self.saved and not self.materialized, "duplicate input")
        self.db.execute("INSERT INTO intents VALUES (?,?,NULL)", (self.index, self.op))
        self.materialized = True


def metered(*args):
    with patch.dict(state.VERSION, {"delta": NEW}), patch.object(sender, "Link", Authorized):
        ORIGINAL(*args)


def verify(root, mode):
    if mode != "input":
        raise Refused("input ledger required")
    storage.verify(root, mode)
    db = storage.host_db(root)
    try:
        row = db.execute("SELECT i FROM last WHERE id=1").fetchone()
        if row is None:
            raise Refused("missing host admission")
        return row[0]
    finally:
        db.close()


def gate(root, interval, version):
    # Called before the child processes are launched; both writers are stopped.
    index = verify(root, "input")
    stores = inspect(root)
    if (version != NEW or tuple(row[0] for row in stores) != SIDES
            or any(row[2] != NEW or row[3] for row in stores)):
        raise Refused("different layout or disabled")
    db = open_db(root, "sender")
    try:
        start, seq, _, _ = snapshot.record(db, interval)
        high = snapshot.tail(db, "intents", "i", start)
        ack = snapshot.tail(db, "accepted", "seq", seq)
        with patch.object(snapshot, "restore", restore):
            restored, known, pending, _ = snapshot.hydrate(db, interval)
        if pending is not None or known != high or index not in (known, known+1):
            raise Refused("unfinished records belong to host only")
        extra = index-known
        completed = restored.link.seq
        if not completed <= ack <= completed+extra:
            raise Refused("unexpected prefix receipts")
        if ack > completed and restored.link.previous[ack][0][:1] != b"W":
            raise Refused("only a flush can precede another subrequest")
        latest, stats = transport.canonical(root, "delta")
        if not ack <= latest[0] <= ack+extra or stats["events"] < restored.confirmed:
            raise Refused("reader ahead or behind")
        return (extra, ack-completed, latest[0]-ack)
    finally:
        db.close()


def only_pair(root, strategy, fault="none", version=None):
    if strategy != "combined":
        raise Refused("unsupported rule")
    with patch.object(engine, "verify", gate), patch.object(sender, "metered", metered):
        return sender.pair(root, strategy, fault, version)


@contextmanager
def rules(mode):
    require(mode in MODES, "layout")
    with patch.object(client, "LOWER_CUTS", CUTS), patch.object(client, "CUTS", client.HOST_CUTS+CUTS):
        if mode == "sole":
            with patch.dict(state.VERSION, {"delta": NEW}), patch.dict(storage.VERSION, HOST), \
                    patch.object(client, "pair", only_pair), patch.object(client, "verify", verify):
                yield
        else:
            yield


def initialize(root, mode):
    with rules(mode):
        charges = storage.bootstrap(root, "input")
        # Same sentinel row for both arms. An absent row is not a fresh stream.
        tick, cpu, before = perf_counter_ns(), process_time_ns(), process()
        db = storage.host_db(root)
        with db:
            db.execute("INSERT INTO last VALUES (1,0,?,NULL)", (b"",))
        db.close()
        charges["host"].update({k: v-before[k] for k, v in process().items()})
        charges["host"].update(ns=perf_counter_ns()-tick, cpu=process_time_ns()-cpu)
        return charges


def inspect_prefix(root, mode):
    with rules(mode):
        if mode == "sole":
            with patch.object(snapshot, "VERSION", NEW), patch.object(snapshot, "record", state.record):
                return gate(root, transport.K, NEW)
        return None


class Channel(client.Host):
    def __init__(self, root, mode, fault="none"):
        with rules(mode):
            super().__init__(root, "input", "combined", fault)

    def close(self):
        with patch.object(client, "LOWER_CUTS", CUTS):
            return super().close()
