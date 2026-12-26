"""Independent short-protocol process. No access to archive arguments or original messages."""
from collections import Counter
from contextlib import closing
from io import BytesIO
import json
import sys

from host.native_cell.owner import expected
from prefix import encoded
from stream_owner import require
from ..drift.wire import DENY, OK, History, Reader, combine, counts
from .codec import greet, recover, reply, request, restore


class Capture:
    def __init__(self, stdin):
        self.source = stdin
        self.packet = bytearray()

    def read(self, n):
        data = self.source.read(n)
        self.packet.extend(data)
        return data


class Incremental(History):
    """Maintain exact rolling sums and verify with the still-current contributions."""
    def __init__(self, name, prior, native):
        super().__init__(name, prior, native)
        self.events = Counter()

    def predict(self, restart):
        if self.name not in ("four", "blend"):
            return super().predict(restart)
        if restart or not self.recent:
            return self.native if self.native is not None else expected(self.prior)
        return expected(combine(self.prior, self.total))

    def add(self, windows, restart):
        if self.name not in ("four", "blend", "all"):
            self.n += 1
            return
        if restart:
            self.events.update(resets=1, cleared=len(self.recent))
            self.recent.clear()
            self.total = self.empty()
        update = counts(windows)
        if self.name != "all":
            if len(self.recent) == 4:
                oldest = self.recent.popleft()
                self.total = [[x-a, y-b] for (x, y), (a, b) in zip(self.total, oldest, strict=True)]
                self.events.update(evicted=1)
            self.recent.append(update)
        self.total = combine(self.total, update)
        self.n += 1
        self.events.update(added=1)
        if self.name != "all":
            witness = self.empty()
            for retained in self.recent:
                witness = combine(witness, retained)
            require(self.total == witness and self.predict(False) == super().predict(False),
                    "rolling count drift")
            self.events.update(checked=1)


class Compact(Reader):
    def register(self, body):
        answer = super().register(body)
        index = json.loads(body)["name"]
        version, feedback, old = self.slots[index]
        self.slots[index] = version, feedback, Incremental(old.name, old.prior, old.native)
        return answer

    def handle(self, msg):
        result = super().handle(msg)
        if msg != b"Z":
            return result
        records = json.loads(result)
        for i, v in enumerate(records):
            v.update(self.slots[i][2].events)
        self.slots.clear()
        self.last.clear()
        return encoded(records)


def main():
    common = None
    with closing(Compact()) as service:
        while True:
            source = Capture(sys.stdin.buffer)
            data = restore(source, common)
            if isinstance(data, tuple):
                require(greet(data) == source.packet, "common data")
                common, answer = data, OK
            else:
                require(request(data, common) == source.packet, "request representation")
                try:
                    answer = service.handle(data)
                except (ValueError, KeyError, PermissionError):
                    answer = DENY
            frame = reply(data, answer)
            require(recover(BytesIO(frame)) == answer, "response changed")
            sys.stdout.buffer.write(frame)
            sys.stdout.buffer.flush()
            if data == b"Z":
                return


if __name__ == "__main__":
    main()
