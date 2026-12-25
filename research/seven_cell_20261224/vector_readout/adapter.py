"""Research-only HIA Q24 matrix readout. One call shares features across heads.

Packing and copies are included; provenance and generation belong to the host.
Importing this adapter does not activate a production model.
"""
import ctypes as ct
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import struct

Q = 1 << 24
WEIGHT_OFFSET = 8 * Q
MAX_ROWS, MAX_FEATURES, MAX_HEADS = 1024, 64, 16
GUARD = 32


@dataclass(frozen=True)
class CallResult:
    wrapper_status: int
    core_status: int
    output: bytes

    @property
    def ok(self):
        return self.wrapper_status == self.core_status == 0


def pack_words(words):
    """Encode exact unsigned words without accepting floats or bools."""
    if any(type(v) is not int or not 0 <= v < 1 << 64 for v in words):
        raise ValueError("expected unsigned 64-bit integer words")
    return struct.pack("<" + "Q" * len(words), *words)


def _guarded(raw):
    return ct.create_string_buffer(b"\xd3" * GUARD + raw + b"\x6b" * GUARD,
                                   len(raw) + 2 * GUARD)


class Readout:
    def __init__(self, shared_path, expected_sha256=None):
        self.path = Path(shared_path).resolve(strict=True)
        self.image_sha256 = sha256(self.path.read_bytes()).hexdigest()
        if expected_sha256 is not None and self.image_sha256 != expected_sha256:
            raise ValueError("readout native image identity mismatch")
        self._library = ct.CDLL(str(self.path))
        self._call = self._library.readout
        self._call.argtypes = [ct.c_size_t] * 3 + [ct.c_void_p, ct.c_size_t] * 3
        self._call.restype = ct.c_uint64
        self.calls = 0

    def call_raw(self, rows, features, heads, weights, inputs, output):
        """Call Core with real guarded allocations, checking write boundaries."""
        if any(type(n) is not int or not 0 <= n < 1 << 64
               for n in (rows, features, heads)):
            raise ValueError("shape scalars must be unsigned 64-bit integers")
        if any(type(raw) is not bytes for raw in (weights, inputs, output)):
            raise TypeError("raw buffers must be immutable bytes")
        sources = [_guarded(weights), _guarded(inputs)]
        destination = _guarded(output)
        before = tuple(bytes(buf) for buf in (*sources, destination))
        packed = self._call(rows, features, heads,
                            ct.byref(sources[0], GUARD), len(weights),
                            ct.byref(sources[1], GUARD), len(inputs),
                            ct.byref(destination, GUARD), len(output))
        self.calls += 1
        after = bytes(destination)
        if tuple(bytes(buf) for buf in sources) != before[:2]:
            raise RuntimeError("native readout mutated a source buffer")
        if (after[:GUARD], after[-GUARD:]) != (before[2][:GUARD], before[2][-GUARD:]):
            raise RuntimeError("native readout changed an output guard")
        result = CallResult(packed >> 32, packed & 0xffffffff, after[GUARD:-GUARD])
        if not result.ok and after != before[2]:
            raise RuntimeError("native rejection modified the output")
        if result.ok:
            if not (rows <= MAX_ROWS and 1 <= features <= MAX_FEATURES
                    and 1 <= heads <= MAX_HEADS
                    and len(weights) == heads * (features + 1) * 8
                    and len(inputs) == rows * features * 8
                    and len(output) >= rows * heads * 8):
                raise RuntimeError("native readout admitted an invalid shape")
            if result.output[rows * heads * 8:] != output[rows * heads * 8:]:
                raise RuntimeError("native readout modified the unused output tail")
        return result

    def scores(self, weights, rows):
        """Return row-major Q24 scores; each signed weight row ends in its bias."""
        heads = len(weights)
        if not 1 <= heads <= MAX_HEADS:
            raise ValueError("head count outside 1..16")
        features = len(weights[0]) - 1
        if not 1 <= features <= MAX_FEATURES or len(rows) > MAX_ROWS:
            raise ValueError("matrix shape outside the readout profile")
        if any(len(head) != features + 1 for head in weights):
            raise ValueError("inconsistent weight row widths")
        if any(len(row) != features for row in rows):
            raise ValueError("inconsistent feature row widths")
        w = [value for head in weights for value in head]
        x = [value for row in rows for value in row]
        if any(type(v) is not int or abs(v) > WEIGHT_OFFSET for v in w):
            raise ValueError("weight outside signed Q24 [-8, 8]")
        if any(type(v) is not int or abs(v) > Q for v in x):
            raise ValueError("feature outside signed Q24 [-1, 1]")
        answer = self.call_raw(len(rows), features, heads,
                               pack_words([v + WEIGHT_OFFSET for v in w]),
                               pack_words([v + Q for v in x]),
                               b"\xa5" * (len(rows) * heads * 8))
        if not answer.ok:
            raise RuntimeError(f"readout rejected: ABI={answer.wrapper_status}, Core={answer.core_status}")
        values = [item[0] for item in struct.iter_unpack("<Q", answer.output)]
        if any(value > Q for value in values):
            raise RuntimeError("native score outside [0, Q]")
        return [values[start:start + heads] for start in range(0, len(values), heads)]
