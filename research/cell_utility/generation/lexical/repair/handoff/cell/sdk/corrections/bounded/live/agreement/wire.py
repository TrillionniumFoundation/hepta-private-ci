"""Top-class hint transport. Metadata is finite, with no current-batch labels."""
from collections import Counter
from contextlib import contextmanager
import subprocess
import sys
from time import process_time_ns
import zlib

from .....telemetry.coder import fixed, unfixed
from ....online import CLASSES
from ..stream import FIELDS, Reader, WINDOWS, forecast, require
from ..pipe import Link, PARTIAL, STOP, SIZE, RECEIPT, menu

VERSION = b"\x04\x01"
MODES = ("preflush", "rank", "relay")
FAULTS = ("preview", "before", "after", "finish")


def order(mass):
    return tuple(sorted(CLASSES, key=mass.__getitem__, reverse=True))


def described(methods, start, ranks):
    raw = menu(methods, start)
    extra = bytearray()
    count = 0
    for i, rank in enumerate(ranks):
        require(0 <= rank < 7, "rank")
        raw[i] |= min(rank, 3) << 6
        if rank >= 3:
            if count % 4 == 0:
                extra.append(0)
            extra[-1] |= (rank-3) << (2*(count % 4))
            count += 1
    return raw, extra, count


def parse(first, get):
    methods, ranks = [], []
    start = bool(first[0] & 32)
    item = first[0]
    while True:
        require((item & 15) < 14 and len(methods) < 65535, "method")
        require(not methods or not (item & 32), "trial start")
        methods.append(item & 15)
        ranks.append(item >> 6)
        if item & 16:
            break
        item = get(1)[0]
    slots = [j for j, v in enumerate(ranks) if v == 3]
    if slots:
        extra = get((len(slots)+3)//4)
        for pos, j in enumerate(slots):
            ranks[j] += (extra[pos//4] >> (2*(pos % 4))) & 3
    return tuple(methods), start, tuple(ranks)


class Worker(Reader):
    def propose(self, methods, start, ranks, mode):
        require(len(self.open) < self.width, "delivery due")
        if start:
            require(not self.open, "unflushed trial")
            self.kt.last.clear()
        if mode == "preflush":
            require(not any(ranks), "unexpected hint")
            _, live = forecast(self.kt, methods)
        elif mode == "relay":
            live = tuple(CLASSES[r] for r in ranks)
        else:
            live = tuple(order(self.kt.forecast(m))[r] for m, r in zip(methods, ranks, strict=True))
        self.open.append((methods, live))
        return live


def serve(fault):
    def get(n):
        raw = sys.stdin.buffer.read(n)
        require(len(raw) == n, "incomplete message")
        return raw

    def send(data=b"K"):
        require(sys.stdout.buffer.write(data) == len(data), "incomplete response")
        sys.stdout.buffer.flush()

    size, = SIZE.unpack(get(2))
    data = get(size)
    require(data[:2] == VERSION, "wrong version")
    names = zlib.decompress(data[2:]).split(b"\0")
    require(len(set(names)) == len(names) == 13, "catalogue")
    send()
    while True:
        start = sys.stdin.buffer.read(1)
        if not start:
            return
        tick = process_time_ns()
        mode = MODES[start[0]]
        width = get(1)[0]
        reader = Worker(width)
        send()
        while True:
            item = get(1)
            if item == STOP:
                require(not reader.open, "pending batch")
                if fault == "finish":
                    return
                send(RECEIPT.pack(*(reader.stats[k] for k in FIELDS), process_time_ns()-tick))
                break
            if item == PARTIAL:
                require(0 < len(reader.open) < width, "unexpected partial")
                if fault == "before":
                    return
                ack = reader.accept(get)
                if fault == "after":
                    return
                send(ack)
                continue
            methods, fresh, ranks = parse(item, get)
            live = reader.propose(methods, fresh, ranks, mode)
            if fault == "preview" and reader.stats["delivered"]:
                return
            send(fixed(live))
            if len(reader.open) == width:
                send(reader.accept(get))


class Channel(Link):
    def __init__(self, child, names):
        self.child, self.cost = child, Counter()
        data = VERSION+zlib.compress(b"\0".join(m.encode("ascii") for m in names), 9)
        self.put("catalogue", SIZE.pack(len(data))+data)
        self.ack("catalogue_ack")
        self.schema = dict(self.cost)

    def branch(self, width, mode):
        require(width in WINDOWS and mode in MODES, "unknown plan")
        self.cost = Counter(self.schema)
        self.direct, self.immediate = False, True
        self.width, self.mode = width, mode
        self.put("start", bytes([MODES.index(mode), width]))
        self.ack("start_ack")
        return self

    def hint(self, methods, fresh, ranks):
        raw, extra, escaped = described(methods, fresh, ranks)
        self.put("menu", raw)
        if extra:
            self.put("extra", extra)
        packed = self.get("preview", (3*len(methods)+7)//8)
        return tuple(unfixed(packed, len(methods))), escaped


@contextmanager
def program(names, fault="none"):
    require(fault in ("none", *FAULTS), "unknown termination")
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".wire", fault],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield Channel(child, names)
        finally:
            child.stdin.close()
            child.stdout.close()
            require(child.wait() == 0, "worker failure")


if __name__ == "__main__":
    serve(sys.argv[1])
