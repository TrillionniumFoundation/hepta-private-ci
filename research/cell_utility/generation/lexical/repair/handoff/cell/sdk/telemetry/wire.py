"""Local-only framed stream to an independent consumer of the permitted public projection."""
from contextlib import contextmanager
from collections import Counter
import struct
import subprocess
import sys
import zlib

from .coder import unfixed
from .model import replay, requests, unpack, pack, CELLS

FRAME = struct.Struct(">cI")
RECEIPT = struct.Struct(">5I")
MODES = {b"G": "global", b"M": "method", b"T": "repeat", b"H": "history", b"E": "mix", b"S": "static"}


def check(x):
    if not x:
        raise ValueError("invalid in-memory public stream")


def serve(read, write):
    prior = records = None
    uploaded = [0]*CELLS
    n = 0
    while True:
        head = read(FRAME.size)
        if not head:
            return
        tag, size = FRAME.unpack(head)
        data = read(size)
        check(len(data) == size)
        receipt = b"K"
        if tag == b"D":
            records = tuple(requests(data))
            n = sum(len(batch) for task in records for trial in task for batch in trial)
        elif tag == b"U":
            peer = unpack(data)
            uploaded = [x+y for x, y in zip(uploaded, peer)]
        elif tag == b"P":
            prior = unpack(data)
            check(all(x >= y for x, y in zip(prior, uploaded)))
            uploaded = [0]*CELLS
        elif tag == b"A":
            histogram = struct.unpack(">7I", data)
            check(sum(histogram) == n)
        else:
            check(records is not None)
            if tag in MODES:
                mode = MODES[tag]
                output, metrics = replay(records, mode, prior, data)
                alerts, hits = metrics["alerts"], metrics["hits"]
            else:
                check(tag in (b"F", b"Z"))
                output = unfixed(data, n) if tag == b"F" else zlib.decompress(data)
                alerts = hits = 0
            check(len(output) == n and all(y < 7 for y in output))
            # Consumer reconstructs every bin, computes the full post-hoc error count and
            # separately validates the alert queue assigned before the current batch.
            receipt = RECEIPT.pack(n, output.count(0), alerts, hits, zlib.crc32(output))
            prior = None
        write(receipt)


@contextmanager
def consumer():
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".wire"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        def send(tag, data, feedback=b"K"):
            message = FRAME.pack(tag, len(data))+data
            check(child.stdin.write(message) == len(message))
            child.stdin.flush()
            report = child.stdout.read(len(feedback))
            check(report == feedback)
            return len(message)+len(report)

        try:
            yield send
        finally:
            child.stdin.close()
            child.stdout.close()
            check(child.wait() == 0)


def transmit(send, mode, data, labels, stats, teach):
    local, peers, prior, _ = teach if teach else (None, [], None, {})
    fees = Counter()
    if prior:
        fees["uplink"] = sum(send(b"U", pack(v)) for v in peers)
        # The aggregate sent to the decoder must equal locally available counts plus uploads.
        check(tuple(map(sum, zip(local, *peers))) == prior)
        fees["seed"] = send(b"P", pack(prior))
    tag = {"fixed": b"F", "zlib": b"Z"}.get(mode)
    if not tag:
        tag, = [k for k, v in MODES.items() if v == mode]
    receipt = RECEIPT.pack(len(labels), labels.count(0), stats.get("alerts", 0), stats.get("hits", 0),
                           zlib.crc32(labels))
    fees["log"] = send(tag, data, receipt)
    fees["cold"] = fees["uplink"]+fees["seed"]+fees["log"]
    return fees


if __name__ == "__main__":
    def respond(data):
        check(sys.stdout.buffer.write(data) == len(data))
        sys.stdout.buffer.flush()

    serve(sys.stdin.buffer.read, respond)
