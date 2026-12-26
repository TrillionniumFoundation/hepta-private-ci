"""A bounded local client accepts integer categories only, never a tool body or identifier."""
from collections import Counter
from io import BytesIO
from zlib import crc32

from ....telemetry.model import Predict
from ...codec import pack
from ...online import prefer
from ..bits import arithmetic, Decode

WINDOWS = (1, 2, 4, 8)
FIELDS = ("events", "errors", "actual_wrong", "live_wrong", "live_missed", "live_false",
          "lost", "gained", "changed", "delivered", "truth_check", "actual_check", "live_check")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(values, size):
    require(isinstance(values, (tuple, list, bytes)) and 0 < len(values) <= 65535, "batch required")
    require(all(type(x) is int and 0 <= x < size for x in values), "category out of range")
    return tuple(values)


def forecast(model, methods):
    rows = [model.forecast(m) for m in methods]
    return rows, tuple(map(prefer, rows))


def encode(direct, labels, estimates):
    if direct:
        return pack(labels, labels, True)
    return arithmetic(labels, estimates)


class Reader:
    """Only the method stream and complete packets are visible to this process."""
    def __init__(self, window, direct=False):
        require(window in WINDOWS, "unsupported waiting bound")
        self.width, self.direct = window, direct
        self.kt = Predict("history", None)
        self.open = []
        self.stats = Counter({k: 0 for k in FIELDS})

    def announce(self, methods, start):
        require(len(self.open) < self.width, "delivery due")
        if start:
            require(not self.open, "cannot cross a trial")
            self.kt.last.clear()
        _, live = forecast(self.kt, methods)
        self.open.append((methods, live))
        return live

    def accept(self, read):
        require(self.open, "no outstanding batch")
        decoder = Decode(read, sum(len(m) for m, _ in self.open), not self.direct)
        values, masses = bytearray(), []
        for methods, live in self.open:
            estimate, actual = forecast(self.kt, methods)
            received = tuple(decoder.next(p, q) for p, q in zip(actual, estimate, strict=True))
            for p, q, y in zip(actual, live, received, strict=True):
                self.stats.update(events=1, errors=int(y == 0), actual_wrong=int(p != y),
                                  live_wrong=int(q != y), live_missed=int(q != 0 and y == 0),
                                  live_false=int(q == 0 and y != 0), lost=int(q != y and p == y),
                                  gained=int(q == y and p != y), changed=int(p != q))
            for key, data in (("truth_check", received), ("actual_check", actual), ("live_check", live)):
                self.stats[key] = crc32(bytes(data), self.stats[key])
            self.kt.update(tuple(zip(methods, received, strict=True)))
            masses.extend(estimate)
            values.extend(received)
        decoder.stream.finish()
        encoded, info = encode(self.direct, values, masses)
        require(decoder.stream.bytes == encoded and decoder.stream.used == info["bits"], "packet mismatch")
        self.open.clear()
        self.stats["delivered"] += 1
        return b"K"


class Attached:
    """In-host subscription. Method delivery and prediction return are local calls."""
    immediate = True

    def __init__(self, window):
        self.reader = Reader(window)
        self.cost = Counter()
        self.width, self.direct = window, False

    def announce(self, methods, start):
        return self.reader.announce(methods, start)

    def deliver(self, packet, partial):
        require(partial == (len(self.reader.open) < self.width), "invalid flush")
        buffer = BytesIO(packet)
        result = self.reader.accept(buffer.read)
        require(buffer.tell() == len(packet) and result == b"K", "incomplete delivery")
        self.cost.update(payload=len(packet), ack=len(result))

    def end(self):
        require(not self.reader.open, "pending")
        return self.reader.stats


class Client:
    """Lifecycle per trial: begin, announce then respond per batch, end. Finish once per stream."""
    def __init__(self, transport):
        self.link = transport
        self.width = transport.width
        self.kt = Predict("history", None)
        self.ready = self.first = self.closed = False
        self.flight = None
        self.batches, self.masses, self.labels = [], [], bytearray()
        self.total = Counter(dict(peak=0, trials=0, batches=0, partial=0, bits=0,
                                  pad=0, direct=0, ceiling=0, peak_events=0))
        self.waits = Counter()
        self.control = Counter()

    def begin(self):
        require(not self.ready and not self.closed, "not between trials")
        self.ready = self.first = True
        self.kt.last.clear()
        self.total["trials"] += 1

    def announce(self, methods):
        require(self.ready and self.flight is None, "new request not due")
        methods = finite(methods, 14)
        estimates, choices = forecast(self.kt, methods)
        peer = self.link.announce(methods, self.first)
        self.first = False
        if self.link.immediate:
            require(len(peer) == len(choices), "incomplete projection")
            self.control["live_check"] = crc32(bytes(peer), self.control["live_check"])
        self.flight = methods, estimates, choices
        return choices, peer

    def respond(self, labels):
        require(self.flight is not None, "announcement required")
        methods, estimates, choices = self.flight
        labels = finite(labels, 7)
        require(len(labels) == len(methods), "a whole batch is required")
        self.control.update(events=len(labels), errors=labels.count(0),
                            actual_wrong=sum(p != y for p, y in zip(choices, labels)))
        self.control["truth_check"] = crc32(bytes(labels), self.control["truth_check"])
        self.control["actual_check"] = crc32(bytes(choices), self.control["actual_check"])
        self.kt.update(tuple(zip(methods, labels, strict=True)))
        self.flight = None
        self.total["batches"] += 1
        self.batches.append(len(labels))
        self.masses.extend(estimates)
        self.labels.extend(labels)
        if len(self.batches) == self.width:
            self.flush()

    def flush(self):
        require(self.flight is None and not self.closed, "unresolved request or already closed")
        if not self.batches:
            return
        partial = len(self.batches) < self.width
        packet, info = encode(self.link.direct, self.labels, self.masses)
        self.link.deliver(packet, partial)
        self.control["delivered"] += 1
        self.total.update(info)
        self.total["peak"] = max(self.total["peak"], len(packet))
        self.total["peak_events"] = max(self.total["peak_events"], len(self.labels))
        self.total["partial"] += partial
        for delay, n in enumerate(reversed(self.batches)):
            self.waits[delay] += n
        self.batches.clear()
        self.masses.clear()
        self.labels.clear()

    def end(self):
        require(self.ready, "no trial")
        self.flush()
        self.ready = False

    def finish(self):
        require(not self.ready and not self.closed, "end every trial before finishing")
        self.closed = True
        status = self.link.end()
        require(all(status[k] == v for k, v in self.control.items()), "receipt mismatch")
        require(status["actual_wrong"]+status["lost"]-status["gained"] == status["live_wrong"], "loss")
        require(sum(self.waits.values()) == status["events"], "waiting histogram")
        wire = self.link.cost
        require(8*wire["payload"] == self.total["bits"]+self.total["pad"], "byte count")
        clean = {k: status[k] for k in FIELDS if not k.endswith("_check")}
        return dict(**self.total, **clean, waits=[self.waits[i] for i in range(self.width)],
                    bytes=dict(wire), total=sum(wire.values()))
