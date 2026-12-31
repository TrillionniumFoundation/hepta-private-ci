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

PROFILE = "hepta.hcsn.gaussian-fixed-hia-service.v1"
BACKEND_SHA256 = "b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98"
MODULES = {
    "cdf": ("gaussian_cdf64",
        "ab630bf047ce98e00f8b61dbe2189d6ff1e9387b04dee940f032fdc6f3190ba0",
        "6205ed8b0d4e4bd14bc697abc2fe0603709c7b71903118c79e17ae3b4811576c"),
    "derivative": ("gaussian_cdf_derivative64",
        "442798e1af0d2cee26f98cef2fe0456cae79b0d3457fcaf54d12dd3fab8da13f",
        "01145a71ec66070d63e5756cd7f47d1417e72a6e42914913734c59c58c58e5ad")}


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
