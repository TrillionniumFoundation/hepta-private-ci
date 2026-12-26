"""Interactive local reading. Acknowledgement is mandatory before sending the next packet."""
from collections import Counter
from contextlib import contextmanager
import struct
import subprocess
import sys
from time import perf_counter_ns, process_time_ns
import zlib

from ...telemetry.model import pack, unpack, requests
from ..pipe import Link, U16, U32
from .engine import Student, SCHEDULE, RULES, divide

VERSION = b"\x02\x01"
FINAL = struct.Struct(">5IQ")


def serve():
    def read(n):
        blob = sys.stdin.buffer.read(n)
        assert len(blob) == n
        return blob

    def send(data=b"K"):
        assert sys.stdout.buffer.write(data) == len(data)
        sys.stdout.buffer.flush()

    data = read(U16.unpack(read(2))[0])
    assert data[:2] == VERSION
    names = zlib.decompress(data[2:]).split(b"\0")
    assert len(names) == len(set(names)) == 13
    send()
    shape = None
    while True:
        start = sys.stdin.buffer.read(1)
        if not start:
            return
        if start == b"D":
            shape = tuple(requests(read(U32.unpack(read(4))[0])))
            send()
            continue
        assert shape is not None
        tick = process_time_ns()
        rule, schedule = RULES[start[0]], SCHEDULE[read(1)[0]]
        prior = unpack(read(U16.unpack(read(2))[0])) if rule.endswith("LL") else None
        student = Student(rule, prior)
        send()
        for group in divide(shape, schedule):
            student.play(group, read)
            send()
        send(FINAL.pack(*student.check(), process_time_ns()-tick))


class Clocked(Link):
    def __init__(self, child, methods):
        self.child, self.cost = child, Counter()
        data = VERSION+zlib.compress(b"\0".join(m.encode("ascii") for m in methods), 9)
        self.put("schema", U16.pack(len(data))+data)
        self.expect("schema", b"K")
        self.schema = self.cost["schema"]

    def deliver(self, stream, rule, schedule, table):
        self.cost.clear()
        self.cost.update(acks=0, payload=0)
        t, c = perf_counter_ns(), process_time_ns()
        prior = table if rule.endswith("LL") else None
        self.put("setup", bytes([RULES.index(rule), SCHEDULE.index(schedule)]))
        if prior:
            data = pack(prior)
            self.put("teaching", U16.pack(len(data))+data)
        self.expect("setup", b"K")
        sender = Student(rule, prior)
        for group in divide(stream, schedule):
            packet = sender.play(group)
            self.put("payload", packet)
            self.expect("acks", b"K")
        result = self.child.stdout.read(FINAL.size)
        *stats, cpu = FINAL.unpack(result)
        assert tuple(stats) == sender.check()
        timing = dict(wall=perf_counter_ns()-t, host=process_time_ns()-c, reader=cpu)
        self.cost["receipt"] += len(result)
        cost = dict(**self.cost, schema=self.schema, directory=self.directory)
        stats = dict(sender.count)
        warm = stats["payload"]+31+stats["packets"]
        cold = sum(cost.values())
        assert cold == warm+self.schema+self.directory+self.cost["teaching"]
        assert stats["packets"] == cost["acks"] and stats["payload"] == cost["payload"]
        assert stats["bits"]+stats["pad"] == 8*stats["payload"]
        assert stats["bits"] <= stats["ceiling"]
        assert sender.largest < 65536
        report = dict(**stats, largest=sender.largest, warm=warm, cold=cold, parts=cost,
                      with_length=warm+2*stats["packets"],
                      online_menu=stats["events"]+2*stats["packets"])
        return report, timing, sender.check()


@contextmanager
def channel(methods):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".channel"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield Clocked(child, methods)
        finally:
            child.stdin.close()
            child.stdout.close()
            if child.wait() != 0:
                raise RuntimeError("local delivery failed")


if __name__ == "__main__":
    serve()
