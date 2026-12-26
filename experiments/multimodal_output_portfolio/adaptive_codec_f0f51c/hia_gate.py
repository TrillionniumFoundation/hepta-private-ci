"""Typed ABI for the verified scalar choice. Scores use 24 fractional bits."""

import ctypes
import hashlib
from pathlib import Path

MAX = 2**32 - 1
ONE = 2**24


def reference(gain, threshold, budget, reserve, fee, valid):
    if valid != 1 or budget < reserve:
        return 2
    return int(gain > threshold and budget >= reserve + fee)


class Gate:
    def __init__(self, path, digest):
        image = Path(path).resolve(strict=True)
        if hashlib.sha256(image.read_bytes()).hexdigest() != digest:
            raise ValueError("unrecognized native image")
        self.library = ctypes.CDLL(str(image))
        self.call = self.library.choose
        self.call.argtypes = [ctypes.c_uint32] * 5 + [ctypes.c_uint8]
        self.call.restype = ctypes.c_uint8

    def __call__(self, gain, threshold, budget, reserve, fee, valid):
        if (
            any(
                type(x) is not int or not 0 <= x <= MAX
                for x in (gain, threshold, budget, reserve, fee)
            )
            or type(valid) is not int
            or not 0 <= valid <= 255
        ):
            raise ValueError("outside scalar wire domain")
        return self.call(gain, threshold, budget, reserve, fee, valid)
