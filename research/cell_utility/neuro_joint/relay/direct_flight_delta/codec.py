"""One publication on fixed, ordered links with pre-negotiated framing."""
from struct import Struct

from ..direct_flight.simulator import check

HEAD = Struct("!HB")
ACK = Struct("!H")
SIZE = 48
STRIDE = (8**128-1)//7
MAX = 2**384-1


def indices(bits):
    check(type(bits) is int and 0 <= bits <= MAX, "bitmap")
    return (bits | bits >> 1 | bits >> 2) & STRIDE


def packet(seq, delta):
    check(1 <= seq <= 576, "sequence")
    positions = indices(delta)
    n = positions.bit_count()
    if n >= 38:
        return HEAD.pack(seq, 255)+delta.to_bytes(SIZE, "little")
    value = 0
    for j in range(n):
        bit = positions & -positions
        k = bit.bit_length()-1
        value |= ((k//3 << 3) | (delta >> k & 7)) << (10*j)
        positions ^= bit
    return HEAD.pack(seq, n)+value.to_bytes((10*n+7)//8, "little")


def read(seq, frame):
    check(len(frame) >= HEAD.size, "missing header")
    got, n = HEAD.unpack_from(frame)
    check(got == seq and 1 <= seq <= 576, "unexpected frame")
    raw = frame[HEAD.size:]
    if n == 255:
        check(len(raw) == SIZE, "dense length")
        data = int.from_bytes(raw, "little")
        check(indices(data).bit_count() >= 38, "dense form")
        return data
    check(n < 38 and len(raw) == (10*n+7)//8, "sparse length")
    value = int.from_bytes(raw, "little")
    last, data = -1, 0
    for _ in range(n):
        slot, mask = value >> 3 & 127, value & 7
        check(slot > last and mask, "nonempty ordered change")
        last = slot
        data |= mask << (3*slot)
        value >>= 10
    check(value == 0, "final padding")
    return data


def combine(base, changes):
    check(len(changes) == 8, "eight cells")
    total = 0
    for v in changes:
        total |= v
    return (base ^ total, total)+tuple(total & ~v for v in changes)


def exchange(base, provisional, old_queued, seq, reverse=False, operation=combine):
    check(len(provisional) == len(old_queued) == 8, "endpoints")
    incoming = [base ^ v for v in provisional]
    up, down, billed = [0]*7, [0]*7, [0]*7
    peers = range(7, 0, -1) if reverse else range(1, 8)
    for i in peers:
        frame = packet(seq, incoming[i])
        decoded = read(seq, frame)
        check(decoded == incoming[i], "upstream")
        incoming[i] = decoded
        ack = ACK.pack(seq)
        up[i-1] = len(frame)+len(ack)
        billed[i-1] = 5+2*old_queued[i]
        check(up[i-1] <= billed[i-1], "nonincreasing upload")
    shared, delta, *personal = operation(base, tuple(incoming))
    old_down = 5+min(48, 2*indices(delta).bit_count())
    standard = 35+2*sum(indices(v).bit_count() for v in incoming[1:])
    uniform = len(packet(seq, delta))+2
    for i in peers:
        frame = packet(seq, personal[i])
        installed = provisional[i] ^ read(seq, frame)
        check(installed == shared, "reconstruct")
        ack = ACK.pack(seq)
        down[i-1] = len(frame)+len(ack)
        check(down[i-1] <= uniform <= old_down, "nonincreasing return")
    check(shared == provisional[0] ^ personal[0], "root")
    return shared, (sum(billed), 7*old_down, standard, sum(up), 7*uniform, sum(down))


class Receiver:
    """Sequential one-shot application. A missing receipt abandons the session."""
    def __init__(self):
        self.expected = 1
        self.applied = self.confirmed = 0
        self.live = True

    def deliver(self, frame, anchor, returned=True):
        check(self.live, "inactive link")
        seq = self.expected
        value = read(seq, frame)
        table = anchor ^ value
        self.expected += 1
        self.applied += 1
        ack = ACK.pack(seq)
        if not returned:
            self.live = False
            return table, None
        self.confirmed += 1
        return table, ack
