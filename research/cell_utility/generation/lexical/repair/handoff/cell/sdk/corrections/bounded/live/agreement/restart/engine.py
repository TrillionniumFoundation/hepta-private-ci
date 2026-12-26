"""Stop both workers mid-protocol; re-create both with nonoverlapping endpoint databases."""
from collections import Counter
from io import BytesIO
import multiprocessing
import os
import struct
from time import perf_counter_ns

from ......telemetry.coder import fixed, unfixed
from ...pipe import menu
from ...stream import require, FIELDS
from ..client import Agree
from ..wire import parse
from .durable import check, dump, open_db, restore, WIDTH, VERSION

SEQ = struct.Struct(">I")
START = struct.Struct(">III")
REPORT = struct.Struct(">"+"I"*len(FIELDS))
METRICS = struct.Struct(">6I")
CRASH_SEND, CRASH_READ = 81, 82
FAULTS = ("preview", "before", "after", "finish")
CTX = multiprocessing.get_context("spawn")


def receive(reader, command):
    body = BytesIO(command[1:])
    if command[:1] == b"M":
        methods, first, ranks = parse(body.read(1), body.read)
        answer = fixed(reader.propose(methods, first, ranks, "preflush"))
    elif command[:1] == b"W":
        answer = reader.accept(body.read)
    elif command == b"F":
        require(not reader.open, "unresolved")
        answer = REPORT.pack(*(reader.stats[k] for k in FIELDS))
    else:
        raise ValueError("command")
    require(not body.read(), "extraneous payload")
    return answer


def reader_process(root, inbound, outbound, fault):
    db = open_db(root, "reader")
    seq, latest, cached, state, complete = db.execute(
        "SELECT seq,request,reply,snapshot,completed FROM latest").fetchone()
    reader = restore(state)
    while True:
        data = inbound.recv_bytes()
        if data == b"":
            db.close()
            return
        current, = SEQ.unpack(data[:4])
        op = data[4:]
        if current == seq:
            require(seq > 0 and op == latest, "repeated request differs")
            outbound.send_bytes(b"C"+cached)
            continue
        require(current == seq+1 and not complete, "sequence gap or closed")
        eligible = reader.stats["delivered"] > 0
        if eligible and fault == "before" and op[:1] == b"W":
            os._exit(CRASH_READ)
        count = reader.stats["events"]
        cached = receive(reader, op)
        complete = int(op == b"F")
        with db:
            if op[:1] == b"W":
                require(reader.stats["events"] > count, "empty consumption")
                db.execute("INSERT INTO consumed VALUES (?,?,?)", (current, count+1, reader.stats["events"]))
            db.execute("UPDATE latest SET seq=?, request=?, reply=?, snapshot=?, completed=? WHERE id=1",
                       (current, op, cached, dump(reader), complete))
        seq, latest = current, op
        if (eligible and ((fault == "after" and op[:1] == b"W")
                          or (fault == "preview" and op[:1] == b"M"))) or (fault == "finish" and complete):
            os._exit(CRASH_READ)
        outbound.send_bytes(b"N"+cached)


class Journal:
    immediate, direct = True, False
    width, mode = WIDTH, "preflush"

    def __init__(self, db, output, source):
        self.db, self.out, self.src = db, output, source
        self.previous = {n: (ask, answer) for n, ask, answer in db.execute(
            "SELECT seq,request,reply FROM accepted ORDER BY seq")}
        self.seq = self.reused = self.sent = self.returned = self.remote_repeat = 0
        self.cost = Counter()
        self.local_only = True

    def rpc(self, op):
        self.seq += 1
        if self.seq in self.previous:
            prior, result = self.previous[self.seq]
            require(prior == op, "local replay differs")
            self.reused += 1
            return result
        require(not self.local_only, "missing local acknowledgement")
        packet = SEQ.pack(self.seq)+op
        self.out.send_bytes(packet)
        try:
            answer = self.src.recv_bytes()
        except EOFError:
            # Abrupt stop at the client while the latest intent is still unconfirmed.
            os._exit(CRASH_SEND)
        require(answer[:1] in (b"C", b"N"), "reply type")
        result = answer[1:]
        self.remote_repeat += int(answer[:1] == b"C")
        self.sent += len(packet)
        self.returned += len(answer)
        with self.db:
            self.db.execute("INSERT INTO accepted VALUES (?,?,?)", (self.seq, op, result))
        return result

    def hint(self, methods, first, ranks):
        require(not any(ranks), "not permitted")
        result = self.rpc(b"M"+menu(methods, first))
        return tuple(unfixed(result, len(methods))), 0

    def deliver(self, packet, partial):
        require(self.rpc(b"W"+packet) == b"K", "rejected")
        self.cost["payload"] += len(packet)

    def end(self):
        result = self.rpc(b"F")
        return dict(zip(FIELDS, REPORT.unpack(result), strict=True))


def apply(client, command):
    kind, value = command[:1], command[1:]
    if kind == b"B":
        client.begin()
    elif kind == b"M":
        local, peer = client.announce(value)
        require(local == peer, "prediction disagreement")
        return bytes(peer)
    elif kind == b"R":
        client.respond(value)
    elif kind == b"E":
        client.end()
    elif kind == b"F":
        row = client.finish()
        return SEQ.pack(row["events"])+SEQ.pack(row["live_wrong"])
    else:
        raise ValueError("input")
    return b"K"


def sender_process(root, inbound, outbound, peer_out, peer_in):
    db = open_db(root, "sender")
    journal = Journal(db, peer_out, peer_in)
    client = Agree(journal)
    known, pending = 0, None
    for i, op, output in db.execute("SELECT i,op,output FROM intents ORDER BY i"):
        require(i == known+1 and pending is None, "inconsistent intent")
        if output is None:
            pending = op
        else:
            require(apply(client, op) == output, "replay disagrees")
            known = i
    journal.local_only = False
    outbound.send_bytes(START.pack(known, journal.reused, client.confirmed))
    while True:
        req = inbound.recv_bytes()
        if req == b"":
            peer_out.send_bytes(b"")
            db.close()
            return
        i, = SEQ.unpack(req[:4])
        op = req[4:]
        if i == known:
            previous_op, result = db.execute("SELECT op,output FROM intents WHERE i=?", (i,)).fetchone()
            require(previous_op == op, "request changed")
        else:
            require(i == known+1, "input gap")
            if pending is not None:
                require(op == pending, "wrong continuation")
            else:
                with db:
                    db.execute("INSERT INTO intents VALUES (?,?,NULL)", (i, op))
            result = apply(client, op)
            with db:
                db.execute("UPDATE intents SET output=? WHERE i=?", (result, i))
            known = i
            pending = None
        outbound.send_bytes(METRICS.pack(client.confirmed, journal.sent, journal.returned,
                                         journal.remote_repeat, journal.reused, journal.seq)+result)


class Pair:
    def __init__(self, root, fault="none", version=VERSION):
        self.start = perf_counter_ns()
        check(root, version)
        require(fault == "none" or fault in FAULTS, "unknown fault phase")
        parent_in, self.to_sender = CTX.Pipe(duplex=False)
        self.from_sender, parent_out = CTX.Pipe(duplex=False)
        request, tx = CTX.Pipe(duplex=False)
        rx, reply = CTX.Pipe(duplex=False)
        self.reader = CTX.Process(target=reader_process, args=(root, request, reply, fault))
        self.sender = CTX.Process(target=sender_process, args=(root, parent_in, parent_out, tx, rx))
        self.reader.start()
        self.sender.start()
        for handle in (parent_in, parent_out, tx, rx, request, reply):
            handle.close()
        self.known, self.reused, self.confirmed = START.unpack(self.from_sender.recv_bytes())
        self.ready = perf_counter_ns()-self.start
        self.metrics = (self.confirmed, 0, 0, 0, self.reused, self.reused)
        self.failed = False

    def step(self, seq, op):
        self.to_sender.send_bytes(SEQ.pack(seq)+op)
        try:
            result = self.from_sender.recv_bytes()
        except EOFError:
            self.failed = True
            return None
        self.metrics = METRICS.unpack(result[:METRICS.size])
        return result[METRICS.size:]

    def close(self):
        if not self.failed:
            self.to_sender.send_bytes(b"")
        self.to_sender.close()
        self.from_sender.close()
        self.sender.join()
        self.reader.join()
        exits = self.sender.exitcode, self.reader.exitcode
        expected = (CRASH_SEND, CRASH_READ) if self.failed else (0, 0)
        require(exits == expected, "unexpected termination")
        self.sender.close()
        self.reader.close()
        return exits
