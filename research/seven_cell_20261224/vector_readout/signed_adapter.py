"""Signed affine Q24 readout for residuals and values, without probability clipping.

The explicit readout_signed symbol prevents accidental use of the probability
profile. Buffer guards and rejection handling are shared with the frozen adapter.
"""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import struct

from adapter import MAX_FEATURES, MAX_HEADS, MAX_ROWS, Q, WEIGHT_OFFSET, Readout, pack_words


class SignedReadout(Readout):
    def __init__(self, shared_path, expected_sha256=None):
        self.path = Path(shared_path).resolve(strict=True)
        self.image_sha256 = sha256(self.path.read_bytes()).hexdigest()
        if expected_sha256 is not None and self.image_sha256 != expected_sha256:
            raise ValueError("signed readout native image identity mismatch")
        self._library = ct.CDLL(str(self.path))
        self._call = self._library.readout_signed
        self._call.argtypes = [ct.c_size_t] * 3 + [ct.c_void_p, ct.c_size_t] * 3
        self._call.restype = ct.c_uint64
        self.calls = 0

    def scores(self, weights, rows):
        """Return signed Q24 integers. Units and residual anchors belong to the host."""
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
            raise RuntimeError(f"signed readout rejected: ABI={answer.wrapper_status}, Core={answer.core_status}")
        values = [item[0] for item in struct.iter_unpack("<q", answer.output)]
        if any(abs(value) > 8 * (features + 1) * Q for value in values):
            raise RuntimeError("native signed score outside the affine bound")
        return [values[start:start + heads] for start in range(0, len(values), heads)]
