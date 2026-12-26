"""Reference and native HIA/C operations on identical little-endian buffers."""
from ctypes import create_string_buffer
from struct import Struct

from ..direct_flight.simulator import check
from ..direct_flight_audit.bitset import MEMBER, SHARED

WORD, FREEZE, EVENT = Struct("<Q"), Struct("<9Q"), Struct("<4Q")
PREFIX = WORD.pack(1)
SIZE, ROWS = 12544, 384
MEMBERS = b"".join(v.to_bytes(32, "little") for v in MEMBER)


def packed(values):
    return b"".join(v.to_bytes(32, "little") for v in values)


def unpacked(data):
    return [int.from_bytes(data[i:i+32], "little") for i in range(0, len(data), 32)]


def make_events(records):
    return PREFIX + b"".join(EVENT.pack(*record) for record in records)


def apply(rows, records):
    for cell, arm, endpoint, flags in records:
        choice = rows[ROWS+cell]
        eligible = MEMBER[cell] & (~choice if arm else choice)
        for p in range(3):
            at = 3*endpoint+p
            if flags & (1 << p):
                rows[at] |= eligible
            elif flags & 8:
                rows[at] &= ~eligible


def reference(rows, frame):
    if not 8 <= len(frame) <= 65544:
        return 100
    k, = WORD.unpack_from(frame)
    if not k and len(frame) == FREEZE.size:
        slots = FREEZE.unpack(frame)[1:]
        if max(slots) >= ROWS:
            return 101
        rows[ROWS:] = [rows[j] for j in slots]
    elif k == 1 and (len(frame)-8) % 32 == 0:
        events = list(EVENT.iter_unpack(frame[8:]))
        if any(c >= 8 or a >= 2 or i >= 128 or not 1 <= f <= 15 for c, a, i, f in events):
            return 101
        apply(rows, events)
    else:
        return 100
    return 0


class Native:
    def __init__(self, entry, initial):
        self.call = entry
        self.buf = create_string_buffer(initial, len(initial))

    def invoke(self, frame, members=MEMBERS):
        return self.call(frame, len(frame), members, len(members), self.buf, len(self.buf))

    def replay(self, frames):
        for b in frames:
            check(self.invoke(b) == 0, "native replay")

    def batch(self, function, data):
        check(function(self.call, data, len(data), MEMBERS, len(MEMBERS), self.buf, len(self.buf)) == 0,
              "batch driver")


def fixtures():
    slots = [0, 1, 2, 3, 380, 381, 382, 383]
    before = packed([0, SHARED, 1 << 255, (1 << 64)-1]*98)
    records = ((7, 0, 127, 8), (0, 1, 0, 7), (0, 1, 0, 4), (5, 0, 126, 11))
    good = FREEZE.pack(0, *slots)
    updates = make_events(records)
    yield good, MEMBERS, before, 0
    yield updates, MEMBERS, before, 0
    yield PREFIX, MEMBERS, before, 0
    yield make_events(records*512), MEMBERS, before, 0
    for frame in (b"", PREFIX[:-1], good[:-1], updates[:-1], make_events(records*513), WORD.pack(2)):
        yield frame, MEMBERS, before, 100
    yield good, MEMBERS[:-1], before, 100
    yield good, MEMBERS, before[:-1], 100
    yield FREEZE.pack(0, *slots[:-1], 384), MEMBERS, before, 101
    for bad in ((8, 0, 0, 4), (1, 2, 0, 1), (3, 1, 128, 3), (1, 1, 3, 0), (0, 1, 7, 16)):
        yield make_events(records+(bad,)), MEMBERS, before, 101
