"""Only a local independent reader, with all application bytes recorded."""
from collections import Counter
from contextlib import contextmanager
import struct
import subprocess
import sys
import zlib

from ..telemetry.model import pack, unpack, requests, directory, replay, labels_for
from .online import run, TRAINED, MODES

VERSION = b"\x01\x01"  # wire format, method directory
U32 = struct.Struct(">I")
U16 = struct.Struct(">H")
END = struct.Struct(">7I")
SCOPED = ("P", "LP", "unknown")


def checked_schema(data):
    if data[:2] != VERSION:
        raise ValueError("wire or directory version")
    names = zlib.decompress(data[2:]).split(b"\0")
    assert len(names) == len(set(names)) == 13
    return names


def complete(row):
    counts, _, truth, guesses, sign, _ = row
    return END.pack(len(truth), counts["wrong"], counts["missed"], counts["false"],
                    zlib.crc32(truth), zlib.crc32(guesses), sign)


def receipt(values, stats):
    return END.pack(len(values), stats["errors"], stats["alerts"], stats["hits"],
                    zlib.crc32(values), 0, 0)


def serve():
    def read(size):
        raw = sys.stdin.buffer.read(size)
        assert len(raw) == size
        return raw

    def number(fmt):
        return fmt.unpack(read(fmt.size))[0]

    def send(blob=b"K"):
        assert sys.stdout.buffer.write(blob) == len(blob)
        sys.stdout.buffer.flush()

    checked_schema(read(number(U16)))
    send()
    shape = None
    while True:
        tag = sys.stdin.buffer.read(1)
        if not tag:
            return
        if tag == b"D":
            shape = tuple(requests(read(number(U32))))
            assert all(0 <= m < 14 for task in shape for trial in task for batch in trial for m, _ in batch)
            send()
            continue
        assert tag in (b"P", b"A") and shape is not None
        mode = MODES[read(1)[0]]
        assert tag != b"A" or mode in ("KT", "KTLL")
        if mode in SCOPED:
            config = read(1)[0]
            if mode == "unknown":
                assert config == 255
            else:
                assert read(1)[0] == config < 8
        ballots = []
        if mode in TRAINED:
            for _ in range(3):
                assert read(1)[0] < 2
                ballots.append(read(42))
        prior = unpack(read(number(U16))) if mode == "KTLL" else None
        send()
        if tag == b"A":
            stream = read(number(U32))
            output, stats = replay(shape, "history", prior, stream)
            send(receipt(output, stats))
        else:
            packets = [read(number(U16)) for _ in shape]
            send(complete(run(shape, mode, ballots, prior, packets)))


class Link:
    def __init__(self, child, names):
        self.child = child
        self.cost = Counter()
        schema = VERSION+zlib.compress(b"\0".join(m.encode("ascii") for m in names), 9)
        self.put("schema", U16.pack(len(schema))+schema)
        self.expect("schema", b"K")
        self.schema = self.cost["schema"]

    def put(self, key, data):
        n = self.child.stdin.write(data)
        assert n == len(data)
        self.cost[key] += n

    def expect(self, key, data):
        self.child.stdin.flush()
        answer = self.child.stdout.read(len(data))
        assert data == answer
        self.cost[key] += len(answer)

    def setup(self, stream):
        self.cost.clear()
        packed = directory(stream)
        self.shape = tuple(requests(packed))
        self.put("directory", b"D"+U32.pack(len(packed))+packed)
        self.expect("directory", b"K")
        self.directory = self.cost["directory"]

    def start(self, name, teaching, tag):
        self.cost.clear()
        self.put("header", tag+bytes([MODES.index(name)]))
        if name in SCOPED:
            self.put("meta", bytes(teaching["versions"]))
        for foreign, row in zip(teaching["foreign"], teaching["rows"], strict=True):
            self.put("remote" if foreign else "local", bytes([foreign])+row)
        if name == "KTLL":
            state = pack(teaching["prior"])
            self.put("local", U16.pack(len(state))+state)
        self.expect("header", b"K")

    def totals(self):
        wire = dict(self.cost, schema=self.schema, directory=self.directory)
        warm = self.cost["header"]+self.cost["payload"]+self.cost["framing"]+self.cost["receipt"]
        return dict(parts=wire, cold=sum(wire.values()), warm=warm,
                    external=self.cost["remote"]+self.cost["meta"])

    def deliver(self, stream, mode, teaching, sender):
        assert sender[2] == labels_for(stream)
        assert run(self.shape, mode, teaching["rows"], teaching["prior"], sender[1]) == sender
        self.start(mode, teaching, b"P")
        for packet in sender[1]:
            self.put("framing", U16.pack(len(packet)))
            self.put("payload", packet)
        self.expect("receipt", complete(sender))
        return self.totals()

    def arithmetic(self, stream, mode, teaching):
        packet, stats = replay(stream, "history", teaching["prior"])
        values = labels_for(stream)
        assert replay(self.shape, "history", teaching["prior"], packet) == (values, stats)
        self.start(mode, teaching, b"A")
        self.put("framing", U32.pack(len(packet)))
        self.put("payload", packet)
        self.expect("receipt", receipt(values, stats))
        return self.totals()


@contextmanager
def reader(names):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".pipe"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield Link(child, names)
        finally:
            child.stdin.close()
            child.stdout.close()
            if child.wait() != 0:
                raise RuntimeError("local reader failed")


if __name__ == "__main__":
    serve()
