"""A local reader must return the referral location before receiving that batch's feedback."""
from collections import Counter
from contextlib import contextmanager
import struct
import subprocess
import sys
import zlib

from .policy import Monitor, ARMS, FIELDS, SPACES, match_config

COUNTS = struct.Struct(">"+"H"*(2*SPACES))
REPORT = struct.Struct(">"+"I"*len(FIELDS))


def metadata(methods):
    names = zlib.compress(b"\0".join(x.encode("ascii") for x in methods), 9)
    return b"D"+struct.pack(">I", len(names))+names


def packed(row):
    data = zlib.compress(COUNTS.pack(*row), 9)
    return struct.pack(">H", len(data))+data


def bitstream(values):
    raw = bytearray((len(values)+7)//8)
    for i, val in enumerate(values):
        raw[i//8] |= int(val) << (i % 8)
    return raw


def status(raw, n):
    return tuple(bool(raw[i//8] & (1 << (i%8))) for i in range(n))


def serve():
    def read(n):
        raw = sys.stdin.buffer.read(n)
        assert len(raw) == n
        return raw

    def send(raw):
        assert sys.stdout.buffer.write(raw) == len(raw)
        sys.stdout.buffer.flush()

    assert read(1) == b"D"
    size, = struct.unpack(">I", read(4))
    names = zlib.decompress(read(size)).split(b"\0")
    assert len(names) == 13 and len(set(names)) == 13
    send(b"K")
    while True:
        start = sys.stdin.buffer.read(1)
        if not start:
            return
        name = ARMS[start[0]]
        number = read(1)[0]
        code = read(1)[0] if name in ("role", "fallback", "P", "LP") else 255
        role = match_config(code)
        combined = None
        for _ in range(number):
            external = read(1)[0]
            if name in ("P", "LP") and external:
                assert read(1)[0] == code != 255
            length, = struct.unpack(">H", read(2))
            state = COUNTS.unpack(zlib.decompress(read(length)))
            combined = tuple(map(sum, zip(combined, state))) if combined else state
        agent = Monitor(name, 16, role, combined)
        send(b"K")
        while True:
            items = read(1)[0]
            if items == 255:
                send(REPORT.pack(*(agent.count[k] for k in FIELDS)))
                break
            if not items:
                agent.open()
                continue
            choice = agent.propose(read(items))
            send(bytes([choice]))
            outcomes = status(read((items+7)//8), items)
            agent.update(outcomes)


class Pipe:
    def __init__(self, child):
        self.child = child
        self.fees = Counter()

    def put(self, name, data):
        sent = self.child.stdin.write(data)
        assert sent == len(data)
        self.fees[name] += sent

    def get(self, name, size):
        self.child.stdin.flush()
        raw = self.child.stdout.read(size)
        assert len(raw) == size
        self.fees[name] += len(raw)
        return raw

    def setup(self, methods):
        self.put("schema", metadata(methods))
        assert self.get("schema", 1) == b"K"
        self.schema = self.fees["schema"]

    def begin(self, name, code, sources):
        self.fees = Counter()
        self.put("setup", bytes([ARMS.index(name), len(sources)]))
        if name in ("role", "fallback", "P", "LP"):
            self.put("metadata", bytes([code]))
        for external, config, row in sources:
            side = "upload" if external else "local"
            self.put(side, bytes([external]))
            if name in ("P", "LP") and external:
                self.put("metadata", bytes([config]))
            self.put(side, packed(row))
        assert self.get("setup", 1) == b"K"

    def new_trial(self):
        self.put("boundary", b"\0")

    def request(self, methods):
        assert 0 < len(methods) < 255
        self.put("requests", bytes([len(methods)])+bytes(methods))
        return self.get("choices", 1)[0]

    def feedback(self, results):
        self.put("feedback", bitstream(results))

    def end(self, count):
        self.put("summary", b"\xff")
        result = REPORT.unpack(self.get("summary", REPORT.size))
        assert all(count[k] == n for k, n in zip(FIELDS, result))
        return dict(parts=self.fees, delivered=sum(self.fees.values()),
                    cold=sum(self.fees.values())+self.schema)


@contextmanager
def receiver():
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".ipc"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield Pipe(child)
        finally:
            child.stdin.close()
            child.stdout.close()
            if child.wait() != 0:
                raise RuntimeError("receiver failed")


if __name__ == "__main__":
    serve()
