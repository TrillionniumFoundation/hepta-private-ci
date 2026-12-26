"""One deferred response, always committed before the next child request."""
from collections import Counter
from functools import partial
import json
import os
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from .....stream import require
from .. import engine, snapshot
from ..delta import transport, state
from ..writes.instrumentation import run_with_counter, TOTALS

MODES = ("separate", "combined")
CASES = tuple((p, mode) for p in (512, 4096) for mode in MODES)
CUTS = ("before_local", "intent", "reader_ack", "staged", "after_output", "before_commit", "after_commit",
        "end_receipt", "first_ack", "second_staged")


class Link(engine.Journal):
    batch = False

    def arm(self, index, op, pending):
        self.index, self.op, self.saved, self.stage, self.n = index, op, pending, None, 0
        if not self.batch and not pending:
            with self.db:
                self.protect()

    def protect(self):
        if not self.saved:
            self.db.execute("INSERT INTO intents VALUES (?,?,NULL)", (self.index, self.op))
            self.saved = True

    def persist(self):
        if self.stage is not None:
            self.db.execute("INSERT INTO accepted VALUES (?,?,?)", self.stage)
            self.stage = None

    def separate_ack(self):
        with self.db:
            self.persist()
        if self.fault == "first_ack" and self.index == 4 and self.n == 1:
            os._exit(91)

    def rpc(self, op):
        if self.local_only:
            return super().rpc(op)
        if self.stage is not None:
            self.separate_ack()
        self.n += 1
        if self.seq+1 in self.previous:
            return super().rpc(op)
        if not self.saved:
            with self.db:
                self.protect()
        if self.fault == "intent" and self.index == 2:
            os._exit(91)
        self.seq += 1
        packet = engine.SEQ.pack(self.seq)+op
        self.out.send_bytes(packet)
        try:
            answer = self.src.recv_bytes()
        except EOFError:
            os._exit(81)
        require(answer[:1] in (b"C", b"N"), "reply type")
        result = answer[1:]
        self.remote_repeat += int(answer[:1] == b"C")
        self.sent += len(packet)
        self.returned += len(answer)
        self.written += len(op)+len(result)
        self.stage = self.seq, op, result
        if (self.fault == "staged" and self.seq == 16) or (self.fault == "second_staged" and self.n == 2):
            os._exit(91)
        if not self.batch:
            self.separate_ack()
        return result


def command(client, position, index, op, pending, interval, fault):
    link, db = client.link, client.link.db
    require(pending is None or pending == op, "wrong continuation")
    link.arm(index, op, pending is not None)
    result = engine.apply(client, op)
    trial = client.total["trials"]
    saving = op == b"E" and trial % interval == 0
    snapshot_blob = state.encode(client, index, interval) if saving else b""
    with db:
        link.protect()
        link.persist()
        db.execute("UPDATE intents SET output=? WHERE i=?", (result, index))
        if fault == "before_local" and op == b"B" and trial == 8:
            os._exit(91)
        if saving:
            db.execute("UPDATE checkpoint SET i=?,seq=?,trial=?,body=? WHERE id=1",
                       (index, link.seq, trial, snapshot_blob))
            db.execute("DELETE FROM intents")
            db.execute("DELETE FROM accepted")
            if fault == "before_commit" and trial == 8:
                os._exit(91)
    if saving:
        if fault == "after_commit" and trial == 8:
            os._exit(91)
        position = index
        link.previous.clear()
    if fault == "after_output" and index == 2:
        os._exit(91)
    return result, position, len(snapshot_blob)


def sender(strategy, root, inbound, outbound, tx, rx, interval, fault):
    db = engine.open_db(root, "sender")
    client, known, pending, (position, _, _) = snapshot.hydrate(db, interval, tx, rx, Link)
    link = client.link
    link.fault, link.written, link.batch = fault, 0, strategy == "combined"
    before = engine.io()
    totals = Counter(cpu=0, wall=0, intents=0, snapshots=0, snapshot_size=0, retry_cpu=0)
    outbound.send_bytes(engine.START.pack(known, link.reused, client.confirmed))
    while True:
        request = inbound.recv_bytes()
        if not request:
            tx.send_bytes(b"")
            peer = json.loads(rx.recv_bytes())
            db.close()
            totals.update(acks=link.written, logical=link.written+totals["intents"]+totals["snapshot_size"])
            outbound.send_bytes(engine.payload(dict(sender=engine.measured(before, totals), reader=peer)))
            return
        tick, cpu = perf_counter_ns(), process_time_ns()
        index, = engine.SEQ.unpack(request[:4])
        op = request[4:]
        if index == known:
            if index == position:
                require(index > 0 and op == b"E", "wrong checkpoint retry")
                result = b"K"
            else:
                original, result = db.execute("SELECT op,output FROM intents WHERE i=?", (index,)).fetchone()
                require(original == op, "conflicting retry")
            totals["retry_cpu"] += process_time_ns()-cpu
        else:
            require(index == known+1, "inconsistent command sequence")
            old, old_writes = TOTALS.copy(), link.written
            accepted = len(op) if pending is None else 0
            result, position, size = command(client, position, index, op, pending, interval, fault)
            pending, known = None, index
            duration = process_time_ns()-cpu
            amount = accepted+len(result)
            totals.update(cpu=duration, wall=perf_counter_ns()-tick, intents=amount,
                          snapshots=int(bool(size)), snapshot_size=size)
            name = op[:1].decode()+str(link.n)+("K" if size else "")
            detail = dict(count=1, cpu=duration, logical=amount+link.written-old_writes+size,
                          **{k: TOTALS[k]-old[k] for k in ("wchar", "syscw", "tx")})
            totals.update({name+"."+k: v for k, v in detail.items()})
        outbound.send_bytes(engine.METRICS.pack(client.confirmed, link.sent, link.returned, link.remote_repeat,
                                                link.reused, link.seq)+result)


def metered(strategy, mode, *args):
    require(mode == "delta" and strategy in MODES, "storage or strategy")
    with patch.object(snapshot, "VERSION", state.VERSION[mode]), patch.object(snapshot, "record", state.record):
        run_with_counter(sender, (strategy, *args))


def pair(root, strategy, fault="none", version=None):
    with patch.object(engine, "CUTS", CUTS), patch.object(transport, "measured_sender", partial(metered, strategy)):
        return transport.pair(root, "delta", fault, version)
