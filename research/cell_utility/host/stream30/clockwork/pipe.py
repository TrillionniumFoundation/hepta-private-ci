"""Two private local unidirectional pipes. Length includes JSON metadata and optional table."""
from collections import Counter
import json
import os
from select import select
import struct
from time import perf_counter_ns as now

from stream_owner import require


def encode(item, table=b""):
    data = json.dumps(item, separators=(",", ":")).encode("ascii")+b"\n"+table
    return struct.pack(">I", len(data))+data


class Stream:
    def __init__(self, receive, send):
        self.reader, self.writer = receive, send
        os.set_blocking(receive, False)
        self.received = bytearray()
        self.count = Counter()

    def put(self, item, table=b""):
        payload = encode(item, table)
        view = memoryview(payload)
        while view:
            n = os.write(self.writer, view)
            require(n > 0, "pipe closed")
            view = view[n:]
        self.count["sent"] += len(payload)
        self.count["packets"] += 1

    def get(self, until=None):
        # Do not block the deadline on an incomplete packet. Leave late bytes pending.
        while True:
            if until is not None and now() >= until:
                return None
            if len(self.received) >= 4:
                size = struct.unpack_from(">I", self.received)[0]
                require(0 < size <= 1 << 20, "packet length")
                if len(self.received) >= 4+size:
                    data = bytes(self.received[4:4+size])
                    del self.received[:4+size]
                    text, separator, payload = data.partition(b"\n")
                    require(separator, "header")
                    self.count["arrived"] += 1
                    return json.loads(text), payload
            seconds = 30 if until is None else max(0, (until-now())/1e9)
            if not select([self.reader], [], [], seconds)[0]:
                require(until is not None, "pipe timeout")
                continue
            packet = os.read(self.reader, 65536)
            require(packet, "pipe ended")
            self.count["read"] += len(packet)
            self.received.extend(packet)

    def close(self):
        os.close(self.reader)
        os.close(self.writer)
