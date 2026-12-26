"""Startup information travels on the existing readiness messages."""
from struct import Struct
from time import process_time_ns, perf_counter_ns
from unittest.mock import patch

from .....stream import require
from .. import snapshot
from ..delta import transport
from ..sole import authority
from ..host import client

PAIR = Struct(">II")
TIME = Struct(">QQ")


class Report:
    def __init__(self, pipe):
        self.pipe = pipe
        self.details = b""
        self.sent = False
        self.tick, self.cpu = perf_counter_ns(), process_time_ns()

    def send_bytes(self, data):
        if not self.sent:
            self.sent = True
            data += self.details+TIME.pack(perf_counter_ns()-self.tick, process_time_ns()-self.cpu)
        self.pipe.send_bytes(data)

    def close(self):
        self.pipe.close()

    def failed(self):
        if self.sent:
            raise
        self.pipe.send_bytes(b"")
        self.close()


def sender(root, inbound, outbound, tx, rx):
    report = Report(outbound)
    original = snapshot.hydrate

    def verified(db, *args):
        restored = original(db, *args)
        model, known, pending, (base, seq, _) = restored
        high = snapshot.tail(db, "intents", "i", base)
        ack = snapshot.tail(db, "accepted", "seq", seq)
        complete = model.link.seq
        require(pending is None and known == high, "incomplete local input")
        require(complete <= ack <= complete+1, "invalid accepted range")
        require(ack == complete or model.link.previous[ack][0][:1] == b"W", "wrong child kind")
        report.details = PAIR.pack(complete, ack)
        return restored

    try:
        with patch.object(snapshot, "hydrate", verified):
            authority.metered("combined", "delta", root, inbound, report, tx, rx, transport.K, "none")
    except Exception:
        report.failed()


def reader(root, incoming, outgoing, ready):
    report = Report(ready)
    original = transport.load

    def verified(db, mode):
        data = original(db, mode)
        report.details = PAIR.pack(data[0], data[-1].stats["events"])
        return data

    try:
        with patch.object(transport, "load", verified):
            transport.measured_reader("delta", report, root, incoming, outgoing, "none")
    except Exception:
        report.failed()


def host(root, index, source, target, ask, receive):
    report = Report(target)
    try:
        client.serve(root, "input", "none", index, source, report, ask, receive)
    except Exception:
        report.failed()
