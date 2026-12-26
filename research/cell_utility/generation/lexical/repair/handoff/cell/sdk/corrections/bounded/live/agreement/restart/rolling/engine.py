"""Two live local processes. End-of-trial checkpoint and truncation share one commit."""
from collections import Counter
import json
import os
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from ....stream import require
from ..engine import Journal, apply, receive, SEQ, START, METRICS, CTX, Pair
from ..durable import open_db, dump, restore
from .snapshot import VERSION, verify, hydrate, encode

CUTS = ("reader_ack", "sender_ack", "before_commit", "after_commit", "end_receipt")


def io():
    stats = dict(line.split(": ") for line in Path("/proc/self/io").read_text().splitlines())
    return {k: int(stats[k]) for k in ("write_bytes", "cancelled_write_bytes")}


def measured(before, counts):
    return dict(**counts, **{k: v-before[k] for k, v in io().items()})


def payload(data):
    return json.dumps(data, sort_keys=True).encode()


class Meter(Journal):
    def rpc(self, op):
        before = self.sent
        reply = super().rpc(op)
        if self.sent != before:
            self.writes += len(op)+len(reply)
            if self.fault == "sender_ack" and self.seq == 16:
                require(op[:1] == b"W", "wrong cut")
                os._exit(91)
        return reply


def receiver(root, inbound, outbound, fault):
    db = open_db(root, "reader")
    seq, op, reply, blob, final = db.execute("SELECT seq,request,reply,snapshot,completed FROM latest").fetchone()
    model = restore(blob)
    before, counts = io(), Counter(cpu=0, logical=0, commits=0)
    while True:
        try:
            body = inbound.recv_bytes()
        except EOFError:
            os._exit(92)
        if not body:
            db.close()
            outbound.send_bytes(payload(measured(before, counts)))
            return
        tick = process_time_ns()
        index, = SEQ.unpack(body[:4])
        command = body[4:]
        if index == seq:
            require(seq and op == command, "conflict")
            outbound.send_bytes(b"C"+reply)
        else:
            require(index == seq+1 and not final, "gap or finished")
            reply = receive(model, command)
            blob = dump(model)
            final = int(command == b"F")
            with db:
                db.execute("UPDATE latest SET seq=?,request=?,reply=?,snapshot=?,completed=? WHERE id=1",
                           (index, command, reply, blob, final))
            seq, op = index, command
            if (fault == "reader_ack" and seq == 16) or (fault == "end_receipt" and final):
                os._exit(92)
            counts.update(logical=len(command)+len(reply)+len(blob), commits=1)
            outbound.send_bytes(b"N"+reply)
        counts["cpu"] += process_time_ns()-tick


def sender(root, inbound, outbound, tx, rx, interval, fault):
    db = open_db(root, "sender")
    client, known, pending, point = hydrate(db, interval, tx, rx, Meter)
    link = client.link
    link.fault, link.writes = fault, 0
    before, counts = io(), Counter(cpu=0, wall=0, intents=0, snapshots=0, snapshot_size=0)
    outbound.send_bytes(START.pack(known, link.reused, client.confirmed))
    while True:
        req = inbound.recv_bytes()
        if not req:
            tx.send_bytes(b"")
            peer = json.loads(rx.recv_bytes())
            db.close()
            counts.update(acks=link.writes, logical=link.writes+counts["intents"]+counts["snapshot_size"])
            outbound.send_bytes(payload(dict(sender=measured(before, counts), reader=peer)))
            return
        t, c = perf_counter_ns(), process_time_ns()
        index, = SEQ.unpack(req[:4])
        op = req[4:]
        repeated = index == known
        if repeated:
            if index == point[0]:
                require(index > 0 and op == b"E", "wrong checkpoint retry")
                result = b"K"
            else:
                original, result = db.execute("SELECT op,output FROM intents WHERE i=?", (index,)).fetchone()
                require(original == op, "conflicting retry")
        else:
            require(index == known+1, "inconsistent event sequence")
            if pending is None:
                with db:
                    db.execute("INSERT INTO intents VALUES (?,?,NULL)", (index, op))
                counts["intents"] += len(op)
            else:
                require(op == pending, "wrong continuation")
            result = apply(client, op)
            trial = client.total["trials"]
            saving = interval and op == b"E" and trial % interval == 0
            checkpoint = encode(client, index, interval) if saving else None
            with db:
                db.execute("UPDATE intents SET output=? WHERE i=?", (result, index))
                counts["intents"] += len(result)
                if saving:
                    db.execute("UPDATE checkpoint SET i=?,seq=?,trial=?,body=? WHERE id=1",
                               (index, link.seq, trial, checkpoint))
                    db.execute("DELETE FROM intents")
                    db.execute("DELETE FROM accepted")
                    if fault == "before_commit" and trial == 8:
                        os._exit(91)
            if saving:
                if fault == "after_commit" and trial == 8:
                    os._exit(91)
                point = (index, link.seq, trial)
                link.previous.clear()
                counts.update(snapshots=1, snapshot_size=len(checkpoint))
            pending = None
            known = index
        if not repeated:
            counts.update(cpu=process_time_ns()-c, wall=perf_counter_ns()-t)
        outbound.send_bytes(METRICS.pack(client.confirmed, link.sent, link.returned, link.remote_repeat,
                                         link.reused, link.seq)+result)


class CheckpointPair(Pair):
    def __init__(self, root, interval, fault="none", version=VERSION):
        start = perf_counter_ns()
        verify(root, interval, version)
        require(fault in CUTS or fault == "none", "not a cutoff")
        host_in, self.to_sender = CTX.Pipe(duplex=False)
        self.from_sender, host_out = CTX.Pipe(duplex=False)
        request, transmit = CTX.Pipe(duplex=False)
        response, reply = CTX.Pipe(duplex=False)
        self.sender = CTX.Process(target=sender, args=(root, host_in, host_out, transmit, response, interval, fault))
        self.reader = CTX.Process(target=receiver, args=(root, request, reply, fault))
        self.reader.start()
        self.sender.start()
        for fd in (host_in, host_out, request, transmit, response, reply):
            fd.close()
        self.known, self.reused, self.confirmed = START.unpack(self.from_sender.recv_bytes())
        self.ready = perf_counter_ns()-start
        self.failed = False
        self.expected = (81 if fault in ("reader_ack", "end_receipt") else 91, 92)

    def close(self):
        log = {}
        if not self.failed:
            self.to_sender.send_bytes(b"")
            log = json.loads(self.from_sender.recv_bytes())
        self.to_sender.close()
        self.from_sender.close()
        self.reader.join()
        self.sender.join()
        status = self.sender.exitcode, self.reader.exitcode
        require(status == (self.expected if self.failed else (0, 0)), "exit status")
        self.sender.close()
        self.reader.close()
        return log
