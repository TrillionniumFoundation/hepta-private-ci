"""Exact-artifact loader for the two qualified HIA Gaussian service exports."""
import ctypes
import hashlib
import json
import math
from numbers import Real
from pathlib import Path
import platform
import struct
import sys

PROFILE = "hepta.hcsn.gaussian-hia-service.v1"
BACKEND_SHA256 = "b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98"
MODULES = {
    "cdf": ("gaussian_cdf64",
        "fe13ba617eb7365098eaf72c86e576ba4e722aa36be6306d5af4a5e46097dcdf",
        "c722a5c5b658c8f9794b7e186c35cfd62a8545e4ec6961d2c114cb79952065df"),
    "derivative": ("gaussian_cdf_derivative64",
        "2eda40c951e9bf1b1095660b5813eb3283a8bf547243aa8ff290b900b3036f61",
        "8a4a410acf7c97ca94832f787e6af523a2a78e21e240e154054085f0b0beb3ee")}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bits(value):
    return struct.unpack("=Q", struct.pack("=d", float(value)))[0]


class ServiceGaussian:
    """No compiler, host CDF, clipping, or numerical fallback in evaluation."""

    def __init__(self, directory):
        if platform.system() != "Linux" or platform.machine() != "x86_64" or sys.byteorder != "little":
            raise ValueError("Declared Linux x86-64 little-endian profile required")
        directory = Path(directory).resolve(strict=True)
        self.manifest = json.loads((directory / "SERVICE_BUILD.json").read_text())
        if (self.manifest.get("schema") != PROFILE
                or self.manifest.get("backend_sha256") != BACKEND_SHA256):
            raise ValueError("Unqualified service build identity")
        self.libraries, self.functions = [], []
        for name, (export, source_sha, native_sha) in MODULES.items():
            record = self.manifest["modules"][name]
            if (record["source_sha256"] != source_sha or record["native_sha256"] != native_sha
                    or sha((directory / (name + ".hepta")).read_bytes()) != source_sha
                    or sha((directory / (name + ".so")).read_bytes()) != native_sha):
                raise ValueError("Gaussian source/native artifact identity mismatch")
            library = ctypes.CDLL(str(directory / (name + ".so")))
            function = getattr(library, export)
            function.argtypes, function.restype = [ctypes.c_uint64], ctypes.c_uint64
            self.libraries.append(library)
            self.functions.append(function)
        self.calls = [0, 0]
        self.maximum_abs_argument = 0.

    def evaluate(self, x, derivative=False):
        if not isinstance(x, Real) or not math.isfinite(x) or abs(x) > 8:
            raise ValueError("real finite Gaussian argument in [-8,8] required")
        index = int(bool(derivative))
        self.maximum_abs_argument = max(self.maximum_abs_argument, abs(float(x)))
        result = self.functions[index](bits(x))
        self.calls[index] += 1
        return struct.unpack("=d", struct.pack("=Q", result))[0]
