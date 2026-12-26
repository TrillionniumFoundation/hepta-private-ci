"""Use the same sender and two spawned processes under three private storage layouts."""
from collections import Counter
from functools import partial
import os
from time import process_time_ns
from unittest.mock import patch

from .....stream import require
from ....wire import Worker
from ...durable import open_db, restore, WIDTH
from .. import engine, snapshot
from ..writes.instrumentation import run_with_counter
from . import state

K = 4
KEYS = state.KEYS
META = "seq,request,reply,completed,"


def create(root, mode):
    with patch.object(snapshot, "VERSION", state.VERSION[mode]):
        snapshot.create(root, K)
    if mode != "existing":
        db = open_db(root, "reader")
        with db:
            for key in KEYS[1:]:
                db.execute(f"ALTER TABLE latest ADD COLUMN {key} BLOB")
            update(db, dict(zip(KEYS, state.blocks(Worker(WIDTH)), strict=True)))
        db.close()


def update(db, fields):
    db.execute("UPDATE latest SET "+",".join(key+"=?" for key in fields)+" WHERE id=1",
               tuple(fields.values()))


def load(db, mode):
    names = ("snapshot",) if mode == "existing" else KEYS
    seq, op, answer, done, *parts = db.execute("SELECT "+META+",".join(names)+" FROM latest").fetchone()
    worker = restore(parts[0]) if mode == "existing" else state.restore(parts)
    return seq, op, answer, done, worker


def canonical(root, mode):
    db = open_db(root, "reader")
    try:
        seq, op, answer, done, model = load(db, mode)
        view = state.blocks(model)
        again = state.rebuilt(view[2:])
        require(again.all == model.kt.all and all(again.counts[m] == model.kt.counts[m] for m in range(14)),
                "count projection differs")
        return (seq, op, answer, done, view), model.stats
    finally:
        db.close()


def measured_sender(mode, *args):
    if mode == "existing":
        run_with_counter(engine.sender, args)
    else:
        with patch.object(snapshot, "VERSION", state.VERSION[mode]), patch.object(snapshot, "record", state.record), \
                patch.object(engine, "encode", state.encode):
            run_with_counter(engine.sender, args)


def changes(mode, command, model, touched):
    if mode == "existing":
        return dict(snapshot=engine.dump(model))
    if mode == "compact":
        return dict(zip(KEYS, state.blocks(model), strict=True))
    if command == b"F":
        return {}
    fields = dict(snapshot=state.window(model))
    if command[:1] == b"W":
        fields["metrics"] = state.report(model)
        for m in touched:
            fields[KEYS[m+2]] = state.sparse(model.kt, m)
    return fields


def receiver(mode, ready, root, inbound, outbound, fault):
    db = engine.open_db(root, "reader")
    seq, op, reply, final, model = load(db, mode)
    ready.send_bytes(b"K")
    ready.close()
    before, counts = engine.io(), Counter(cpu=0, logical=0, commits=0)
    while True:
        try:
            body = inbound.recv_bytes()
        except EOFError:
            os._exit(92)
        if not body:
            db.close()
            outbound.send_bytes(engine.payload(engine.measured(before, counts)))
            return
        tick = process_time_ns()
        index, = engine.SEQ.unpack(body[:4])
        command = body[4:]
        if index == seq:
            require(seq and op == command, "conflict")
            outbound.send_bytes(b"C"+reply)
        else:
            require(index == seq+1 and not final, "gap or finished")
            touched = ()
            if mode == "delta" and command[:1] == b"W":
                touched = sorted({m for methods, _ in model.open for m in methods})
            reply = engine.receive(model, command)
            fields = changes(mode, command, model, touched)
            final = int(command == b"F")
            with db:
                update(db, dict(seq=index, request=command, reply=reply, completed=final, **fields))
            seq, op = index, command
            if (fault == "reader_ack" and seq == 16) or (fault == "end_receipt" and final):
                os._exit(92)
            command_size, data_size = len(command)+len(reply), sum(map(len, fields.values()))
            counts.update(ack=command_size, logical=command_size+data_size, commits=1,
                          head=len(fields.get("snapshot", b"")), reports=len(fields.get("metrics", b"")))
            if mode != "existing":
                counts.update(methods=data_size-len(fields.get("snapshot", b""))-len(fields.get("metrics", b"")),
                              columns=len(fields)-int("snapshot" in fields)-int("metrics" in fields))
            outbound.send_bytes(b"N"+reply)
        counts["cpu"] += process_time_ns()-tick


def measured_reader(mode, ready, *args):
    run_with_counter(receiver, (mode, ready, *args))


def pair(root, mode, fault="none", version=None):
    # Verify the same schema and progress as rolling, decoding split columns when needed.
    def joined(header):
        db = open_db(root, "reader")
        try:
            blocks = db.execute("SELECT "+",".join(KEYS)+" FROM latest WHERE id=1").fetchone()
            require(blocks[0] == header, "inconsistent header")
            return state.restore(blocks)
        finally:
            db.close()

    ready, signal = engine.CTX.Pipe(duplex=False)
    expected = state.VERSION[mode]
    reader = restore if mode == "existing" else joined
    record = state.ORIGINAL if mode == "existing" else state.record
    try:
        with patch.object(snapshot, "VERSION", expected), patch.object(snapshot, "record", record), \
                patch.object(snapshot, "restore", reader), patch.object(engine, "sender", partial(measured_sender, mode)), \
                patch.object(engine, "receiver", partial(measured_reader, mode, signal)):
            channel = engine.CheckpointPair(root, K, fault, version or expected)
        signal.close()
        require(ready.recv_bytes() == b"K", "reader not ready")
        return channel
    finally:
        signal.close()
        ready.close()
