from collections import Counter
import ctypes
import itertools
import json
import random
import struct
import threading

MASK = (1 << 64) - 1
MINIMUM, MAXIMUM = -(1 << 63), (1 << 63) - 1
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2


def cases():
    values = {MINIMUM, MINIMUM + 1, MAXIMUM, MAXIMUM - 1, -3, -1, 0, 1, 3}
    for power in (1, 16, 31, 32, 33, 47, 48, 62, 63):
        for step in (-1, 0, 1):
            for sign in (-1, 1):
                value = sign * ((1 << power) + step)
                if MINIMUM <= value <= MAXIMUM:
                    values.add(value)
    result = list(itertools.product(sorted(values), repeat=2))
    for left in range(-511, 512, 2):
        for right in (-(1 << 31) - 1, -(1 << 31), -(1 << 31) + 1,
                      (1 << 31) - 1, 1 << 31, (1 << 31) + 1):
            result.append((left, right))
    rng = random.Random(0x4e44555f51433332)
    for _ in range(12288):
        pair = []
        for __ in range(2):
            bits = rng.choice((0, 1, 16, 31, 32, 33, 47, 48, 62, 63))
            value = rng.getrandbits(bits)
            pair.append(-value if rng.randrange(2) else value)
        result.append(tuple(pair))
    # Reach each signed output boundary from above and below with independent
    # operand construction; these are inputs, not an alternate implementation.
    for left in (1, 3, (1 << 16) - 1, 1 << 31, (1 << 32) - 1,
                 1 << 32, (1 << 32) + 1, (1 << 48) - 1):
        for endpoint in (MINIMUM, MAXIMUM):
            center = (endpoint << 32) // left
            for step in range(-3, 4):
                right = center + step
                if MINIMUM <= right <= MAXIMUM:
                    result.extend(((left, right), (right, left)))
    old = list(dict.fromkeys(result))
    assert len(old) == len(set(old)) == 17689
    a, b = 67_280_421_310_721, 588_790_624_157_696
    supplement = [(sa * left, sb * right) for left, right in ((a, b), (b, a))
                  for sa, sb in ((1, 1), (1, -1), (-1, 1), (-1, -1))]
    assert len(supplement) == len(set(supplement)) == 8 and not set(old) & set(supplement)
    return old + supplement


def request(left, right):
    return struct.pack("<4Q", 1, 0, left & MASK, right & MASK)


class Guard:
    def __init__(self, data):
        self.data = bytes(data)
        self.raw = (ctypes.c_ubyte * (33 + len(data) + 49))()
        ctypes.memset(self.raw, 0xa5, len(self.raw))
        if data:
            ctypes.memmove(ctypes.addressof(self.raw) + 33, data, len(data))
        self.pointer = ctypes.cast(ctypes.byref(self.raw, 33), ctypes.c_void_p)
        self.before = bytes(self.raw)

    def verify(self, expected):
        expected = self.before[:33] + bytes(expected) + self.before[33 + len(self.data):]
        if bytes(self.raw) != expected:
            raise AssertionError("buffer body, prefix or suffix changed unexpectedly")


class Probe:
    def __init__(self, path, symbol, output):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.output = output
        self.lock = threading.Lock()
        self.counts = Counter()

    def call(self, raw, code, expected, label, capacity=24, workspace=b""):
        source, output, work = Guard(raw), Guard(b"\x6d" * capacity), Guard(workspace)
        actual = self.function(source.pointer, len(raw), output.pointer, capacity, work.pointer, len(workspace))
        record = {"label": label, "request_hex": raw.hex(), "capacity": capacity,
                  "workspace_hex": workspace.hex(), "code": actual, "expected_code": code,
                  "output_hex": bytes(output.raw)[33:33 + capacity].hex(),
                  "expected_hex": None if expected is None else expected.hex()}
        with self.lock:
            self.output.write(json.dumps(record, sort_keys=True) + "\n")
            self.counts[label.split("/", 1)[0]] += 1
        if actual != code:
            raise AssertionError(record)
        source.verify(raw)
        work.verify(workspace)
        output.verify(output.data if expected is None else expected + output.data[len(expected):])
