"""An actual anonymous local pipe, without a preloaded method sequence."""
from collections import Counter
from contextlib import contextmanager
import struct
import subprocess
import sys
from time import process_time_ns
import zlib

from ....telemetry.coder import fixed, unfixed
from .stream import FIELDS, Reader, WINDOWS, require

VERSION = b"\x03\x01"
PARTIAL, STOP = b"\xfe", b"\xff"
SIZE = struct.Struct(">H")
RECEIPT = struct.Struct(">"+"I"*len(FIELDS)+"Q")
MODES = ("preview", "subscribe", "direct")


def menu(methods, first):
    data = bytearray(methods)
    data[0] |= 32 if first else 0
    data[-1] |= 16
    return data


def read_menu(value, read):
    first = bool(value[0] & 32)
    out = []
    while True:
        code = value[0]
        require(code < 64 and (code & 15) < 14 and len(out) < 65535, "method class")
        if out:
            require(not code & 32, "start flag must lead")
        out.append(code & 15)
        if code & 16:
            return tuple(out), first
        value = read(1)


def serve():
    def get(n):
        result = sys.stdin.buffer.read(n)
        require(len(result) == n, "incomplete")
        return result

    def send(data=b"K"):
        require(sys.stdout.buffer.write(data) == len(data), "incomplete reply")
        sys.stdout.buffer.flush()

    size, = SIZE.unpack(get(2))
    spec = get(size)
    require(spec[:2] == VERSION, "protocol or catalogue version")
    names = zlib.decompress(spec[2:]).split(b"\0")
    require(len(set(names)) == len(names) == 13, "directory")
    send()
    while True:
        start = sys.stdin.buffer.read(1)
        if not start:
            return
        tick = process_time_ns()
        mode, bound = MODES[start[0]], get(1)[0]
        receiver = Reader(bound, mode == "direct")
        send()
        while True:
            request = get(1)
            if request == STOP:
                require(not receiver.open, "unfinished stream")
                send(RECEIPT.pack(*(receiver.stats[k] for k in FIELDS), process_time_ns()-tick))
                break
            if request == PARTIAL:
                require(0 < len(receiver.open) < bound, "unexpected flush")
                send(receiver.accept(get))
                continue
            methods, first = read_menu(request, get)
            predicted = receiver.announce(methods, first)
            if mode == "preview":
                send(fixed(predicted))
            if len(receiver.open) == bound:
                send(receiver.accept(get))


class Link:
    def __init__(self, child, names):
        self.child, self.cost = child, Counter()
        data = VERSION+zlib.compress(b"\0".join(m.encode("ascii") for m in names), 9)
        self.put("catalogue", SIZE.pack(len(data))+data)
        self.ack("catalogue_ack")
        self.schema = dict(self.cost)

    def put(self, name, data):
        n = self.child.stdin.write(data)
        require(n == len(data), "incomplete send")
        self.cost[name] += n

    def get(self, name, n):
        self.child.stdin.flush()
        data = self.child.stdout.read(n)
        require(len(data) == n, "incomplete response")
        self.cost[name] += n
        return data

    def ack(self, name):
        require(self.get(name, 1) == b"K", "receipt")

    def branch(self, width, mode):
        require(width in WINDOWS and mode in MODES, "unsupported branch")
        self.cost = Counter(self.schema)
        self.width = width
        self.immediate, self.direct = mode == "preview", mode == "direct"
        self.put("start", bytes((MODES.index(mode), width)))
        self.ack("start_ack")
        return self

    def announce(self, methods, start):
        self.put("menu", menu(methods, start))
        if self.immediate:
            vector = self.get("preview", (3*len(methods)+7)//8)
            return tuple(unfixed(vector, len(methods)))
        self.child.stdin.flush()
        return None

    def deliver(self, packet, partial):
        if partial:
            self.put("flush", PARTIAL)
        self.put("payload", packet)
        self.ack("ack")

    def end(self):
        self.put("stop", STOP)
        *stats, self.cpu = RECEIPT.unpack(self.get("receipt", RECEIPT.size))
        return dict(zip(FIELDS, stats, strict=True))


@contextmanager
def local_program(names):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".pipe"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield Link(child, names)
        finally:
            child.stdin.close()
            child.stdout.close()
            if child.wait() != 0:
                raise RuntimeError("local stream failed")


if __name__ == "__main__":
    serve()
