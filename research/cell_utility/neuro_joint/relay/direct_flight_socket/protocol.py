"""Measured byte streams under a fixed local schedule."""
from hashlib import sha256
from struct import Struct

from ..direct_flight.simulator import check
from ..direct_flight_graph.wire import ACK
from ..direct_flight_graph.wire import HEADER, accept, timed
from ..direct_flight_stream.state import PAIRS, SIZE, mask, merge
from ..direct_flight_stream.wire import receive, wire

SHORT = Struct("!HB")
ECHO = Struct("!H")
MODES = ("original", "short", "delta")


def sparse(before, facts):
    after = merge([before, facts])
    return after, {i: after[i] for i in facts if before.get(i) != after[i]}


def diff(prior, table):
    if prior == table:
        return {}
    changes = {i: mask(table, i) for i in range(PAIRS) if mask(prior, i) != mask(table, i)}
    return table if 2*len(changes) >= SIZE else changes


def install(prior, value):
    if type(value) is bytes:
        check(len(value) == SIZE, "full state")
        return value
    bits = int.from_bytes(prior, "little")
    for i, v in value.items():
        check(0 <= i < PAIRS and 0 <= v < 8, "delta")
        bits = (bits & ~(7 << (3*i))) | (v << (3*i))
    return bits.to_bytes(SIZE, "little")


def encode_short(number, value):
    check(1 <= number <= 576, "round")
    if type(value) is bytes:
        check(len(value) == SIZE, "state length")
        return SHORT.pack(number, 255)+value
    return SHORT.pack(number, len(value))+b"".join(bytes(x) for x in sorted(value.items()))


def decode_short(number, upward, packet):
    check(len(packet) >= SHORT.size, "short header")
    seq, n = SHORT.unpack_from(packet)
    body = packet[SHORT.size:]
    check(seq == number and 1 <= seq <= 576, "stale round")
    if n == 255:
        check(not upward and len(body) == SIZE, "full downlink")
        return body
    check(n <= PAIRS and len(body) == 2*n, "entry count")
    pairs = list(zip(body[::2], body[1::2], strict=True))
    data = dict(pairs)
    check(pairs == sorted(data.items()), "entry order")
    check(all(i < PAIRS and (1 <= v <= 15 if upward else 0 <= v < 8) for i, v in pairs), "entry")
    return data


def encode(kind, src, dst, context, n, value):
    if kind in (5, 6):
        return HEADER.pack(b"FS02", kind, src, dst, context, 0, 0)
    if n:
        return encode_short(n, value)
    return wire(kind, src, dst, context, value)


def decode(kind, src, dst, context, n, packet):
    if kind in (5, 6):
        check(packet == encode(kind, src, dst, context, 0, None), "handshake")
        return None, ACK.pack(b"FA01", kind, dst, src, sha256(packet).digest())
    if n:
        return decode_short(n, dst == 0, packet), ECHO.pack(n)
    return receive(packet, kind, src, dst, context)


def confirm(kind, src, dst, n, message, ack):
    if n:
        check(ack == ECHO.pack(n), "incorrect receipt")
    else:
        accept(message, ack, kind, src, dst)


class Link:
    def __init__(self, stream, local, remote, times):
        stream.settimeout(60)
        self.stream, self.local, self.remote, self.times = stream, local, remote, times
        self.stats = dict(sent=0, received=0, headers=0, bodies=0, receipts=0,
                          proposed=0, applied=0, confirmed=0)

    def send(self, data):
        self.stream.sendall(data)
        self.stats["sent"] += len(data)

    def read(self, count):
        data = bytearray()
        while len(data) < count:
            chunk = self.stream.recv(count-len(data))
            if not chunk:
                raise EOFError("incomplete transfer")
            data.extend(chunk)
            self.stats["received"] += len(chunk)
        return bytes(data)

    def publish(self, kind, context, value=None, n=0):
        a, b = self.local, self.remote
        packet = timed(self.times, "encode", encode, kind, a, b, context, n, value)
        self.stats["proposed"] += 1
        self.send(packet)
        h = SHORT.size if n else HEADER.size
        self.stats["headers"] += h
        self.stats["bodies"] += len(packet)-h
        receipt = self.read(ECHO.size if n else ACK.size)
        timed(self.times, "confirm", confirm, kind, a, b, n, packet, receipt)
        self.stats["confirmed"] += 1

    def consume(self, kind, context, n=0, prior=None, fault=None):
        if n:
            head = self.read(SHORT.size)
            seq, count = SHORT.unpack(head)
            check(n == seq and (count <= PAIRS or count == 255), "short format")
            size = SIZE if count == 255 else count*2
        else:
            head = self.read(HEADER.size)
            size = HEADER.unpack(head)[-1]
            check(size <= 2*PAIRS, "payload bound")
        packet = head+self.read(size)
        value, receipt = timed(self.times, "decode", decode, kind, self.remote, self.local, context, n, packet)
        if prior is not None:
            value = timed(self.times, "install", install, prior, value)
        self.stats["applied"] += 1
        if fault == "missing":
            self.stream.close()
            return value
        if fault == "wrong":
            receipt = ECHO.pack(n-1)
        self.send(receipt)
        self.stats["receipts"] += len(receipt)
        return value
