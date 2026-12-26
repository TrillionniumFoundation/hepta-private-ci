"""One ephemeral numeric worker. Only the simulated coordinator can start and feed it."""
import os
import struct
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from ..cadence import stream
from ..native_edit import engine
from ..amplitude.signals import check

HEADER = struct.Struct("!4sIII")
RECEIPT = struct.Struct("!4sIII?dd")
EXIT = 73


def rule(tasks):
    return "edit" if 59 <= tasks <= 81 else "bp"


def pack(x, y, lengths, version):
    engine.valid(x, y)
    check(1 <= len(lengths) <= 103 and min(lengths) >= 1 and sum(lengths)==len(y))
    header = HEADER.pack(b"ORD1", len(y), len(lengths), version)
    return b"".join((header, np.asarray(lengths, "<i8").tobytes(),
                    x.astype("<f8", copy=False).tobytes(), y.astype("<f8", copy=False).tobytes()))


def unpack(frame):
    check(len(frame) >= HEADER.size)
    magic, n, tasks, version = HEADER.unpack_from(frame)
    check(magic == b"ORD1" and 1 <= tasks <= 103 and 1 <= n <= 16384 and 0 < version < 2**31)
    start = HEADER.size+8*tasks
    check(len(frame) == start+8*n*257)
    lengths = np.frombuffer(frame, "<i8", tasks, HEADER.size)
    check(np.min(lengths) >= 1 and np.max(lengths) <= n and int(lengths.sum()) == n)
    x = np.frombuffer(frame, "<f8", 256*n, start).reshape(n, 4, 64)
    y = np.frombuffer(frame, "<f8", n, start+8*256*n)
    return x, y, tasks, version


def run(path, cut):
    check(cut in ("before", "after", "recover"))
    x, y, tasks, version = unpack(sys.stdin.buffer.read(34*1024*1024))
    dll = engine.link(path)
    with engine.Engine(dll) as app:
        app.add(x, y)
        if cut == "before":
            os._exit(EXIT)
        p, record = stream.gate(app, rule(tasks))
        if cut == "after":
            os._exit(EXIT)
        payload = RECEIPT.pack(b"RET1", len(y), tasks, version, record["reached"],
                               record["target"], record["objective"])
        sys.stdout.buffer.write(payload+p.astype("<f8",copy=False).tobytes())


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run(*sys.argv[1:])
