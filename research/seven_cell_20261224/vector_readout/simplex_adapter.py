"""Research adapter for the separately named affine simplex Q24 profile.

The native entry validates the complete quantized model over the input box.
This adapter never repairs parameters or renormalizes an invalid native result.
Image hashing followed by CDLL is a research identity check, not an owned loader.
"""
import ctypes as ct
from hashlib import sha256
from pathlib import Path

from adapter import Q, Readout


class SimplexReadout(Readout):
    def __init__(self, shared_path, expected_sha256=None):
        self.path = Path(shared_path).resolve(strict=True)
        self.image_sha256 = sha256(self.path.read_bytes()).hexdigest()
        if expected_sha256 is not None and self.image_sha256 != expected_sha256:
            raise ValueError("simplex readout native image identity mismatch")
        self._library = ct.CDLL(str(self.path))
        self._call = self._library.readout_simplex
        self._call.argtypes = [ct.c_size_t] * 3 + [ct.c_void_p, ct.c_size_t] * 3
        self._call.restype = ct.c_uint64
        self.calls = 0

    def scores(self, weights, rows):
        """Return nonnegative Q24 rows whose integer total is exactly Q."""
        result = super().scores(weights, rows)
        if any(sum(row) != Q for row in result):
            raise RuntimeError("native simplex row does not sum exactly to Q")
        return result
