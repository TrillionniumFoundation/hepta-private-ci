"""Binary64 comparison boundary only; no floating arithmetic or model execution."""
import math
import struct

PATTERNS = (
    0x0000000000000000, 0x8000000000000000,
    0x0000000000000001, 0x8000000000000001,
    0x000fffffffffffff, 0x800fffffffffffff,
    0x0010000000000000, 0x8010000000000000,
    0x3ff0000000000000, 0xbff0000000000000,
    0x7fefffffffffffff, 0xffefffffffffffff,
    0x7ff0000000000000, 0xfff0000000000000,
    0x7ff8000000000001, 0xfff8000000000001,
)


def value(word):
    if type(word) is not int or not 0 <= word < 1 << 64:
        raise ValueError('Expected one exact unsigned 64-bit word')
    return struct.unpack('<d', word.to_bytes(8, 'little'))[0]


def expected(left, right):
    a, b = value(left), value(right)
    if not math.isfinite(a) or not math.isfinite(b):
        return 2
    return int(a <= b)


def workload():
    return {'schema': 'hepta.hia.agent.workload.v1', 'warmup_iterations': 0,
            'repetitions': 1, 'cases': [
                {'function': 'finite_le', 'arguments': [left, right],
                 'expected': {'status': 'returned', 'values': [expected(left, right)]}}
                for left in PATTERNS for right in PATTERNS]}
