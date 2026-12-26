from ctypes import create_string_buffer
from itertools import product
from struct import Struct

from ..direct_flight.simulator import check, digest
from ..direct_flight_retry.policy import RULES, decide

FRAME, FLAGS = Struct("<33Q"), Struct("<8Q")
CODES = ("none",)+RULES


def pack(rule, triples, profiles, arms, valid):
    return FRAME.pack(CODES.index(rule), *(value for cell in zip(triples, profiles, arms, valid, strict=True)
                                             for value in cell))


class Native:
    def __init__(self, function):
        self.call = function
        self.buf = create_string_buffer(FLAGS.size)

    def encoded(self, data):
        check(self.call(data, len(data), self.buf, len(self.buf)) == 0, "native decision")
        return FLAGS.unpack(self.buf.raw)

    def __call__(self, *args):
        return self.encoded(pack(*args))


def fixtures():
    for rule, m, p, ok in product(CODES, range(8), range(3), (0, 1)):
        a = int(not m & (1 << p))
        args = (rule, (m,)*8, (p,)*8, (a,)*8, (ok,)*8)
        yield pack(*args), FLAGS.size, 0, FLAGS.pack(*decide(*args))
    example = [2]+[3, 0, 0, 0]*8
    good = FRAME.pack(*example)
    for data, size in ((b"", 64), (good[:-1], 64), (good+b"x", 64), (good, 63), (good, 65)):
        yield data, size, 100, None
    for i, v in ((0, 4), (1, 8), (5, 2**64-1), (30, 3), (31, 1), (31, 2), (32, 2)):
        altered = example.copy()
        altered[i] = v
        yield FRAME.pack(*altered), 64, 101, None


def check_native(function):
    log = []
    for data, size, expected, output in fixtures():
        sentinel = b"Z"*size
        buf = create_string_buffer(sentinel, size)
        status = function(data, len(data), buf, len(buf))
        check(status == expected and buf.raw == (output if output else sentinel), "fixture and no write")
        log.append([status, buf.raw.hex()])
    return dict(total=len(log), valid=sum(x[0] == 0 for x in log), trace=digest(log))
