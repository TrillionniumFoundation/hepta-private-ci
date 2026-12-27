#!/usr/bin/env python3
"""Hash-bound native H3 selector; Bayesian belief and physics remain host-owned."""
import ctypes
import fcntl
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import stat
import weakref

if __package__:
    from .compile_selector import SB, SW, GENERATION, ALPHA
else:
    from compile_selector import SB, SW, GENERATION, ALPHA

# Linux UAPI from linux/fcntl.h. Some Python builds omit these constants.
F_ADD_SEALS = getattr(fcntl, "F_ADD_SEALS", 1033)
F_GET_SEALS = getattr(fcntl, "F_GET_SEALS", 1034)
MEMFD_SEALS = (getattr(fcntl, "F_SEAL_SEAL", 1) | getattr(fcntl, "F_SEAL_SHRINK", 2)
               | getattr(fcntl, "F_SEAL_GROW", 4) | getattr(fcntl, "F_SEAL_WRITE", 8))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read_snapshot(path, limit):
    """Read a regular file once; all subsequent validation consumes these bytes."""
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > limit:
            raise ValueError("native bundle file exceeds its regular-file bound")
        content = stream.read(limit + 1)
    if len(content) > limit:
        raise ValueError("native bundle file exceeds its byte bound")
    return content


class NativeH3Selector:
    """Execute only the retained integer head; never substitute a host argmax."""

    def __init__(self, directory):
        root = Path(directory).resolve()
        binding = json.loads(read_snapshot(root / "binding.json", 16384))
        identity = binding.pop("identity")
        if hashlib.sha256(canonical(binding)).hexdigest() != identity:
            raise ValueError("native binding identity differs")
        expected = {"selector.hiaasm", "weights.json", "artifacts/selector.so"}
        if set(binding["files"]) != expected:
            raise ValueError("unexpected native artifact inventory")
        snapshots = {}
        for name, sha in binding["files"].items():
            content = read_snapshot(root / name, 65536)
            if hashlib.sha256(content).hexdigest() != sha:
                raise ValueError("native source, weights or ELF identity differs")
            snapshots[name] = content
        if (binding["source_artifact"]["sha256"] != binding["files"]["selector.hiaasm"]
                or binding["native_artifact"]["sha256"] != binding["files"]["artifacts/selector.so"]):
            raise ValueError("retained artifact bindings differ")
        weights = json.loads(snapshots["weights.json"])
        if (weights["numeric_digest"] != GENERATION or weights["alpha_tensor_digest"] != ALPHA
                or weights["belief_scale"] != SB or weights["weight_scale"] != SW
                or weights["common_offset"] != 1 or weights["horizon"] != 3
                or len(weights["root_actions"]) != 128):
            raise ValueError("unsupported frozen control profile")
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise RuntimeError("retained ELF requires Linux x86-64")
        descriptor = os.memfd_create("hcsn-h3-verified", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        try:
            data = memoryview(snapshots["artifacts/selector.so"])
            while data:
                written = os.write(descriptor, data)
                if written <= 0:
                    raise OSError("could not write verified ELF snapshot")
                data = data[written:]
            fcntl.fcntl(descriptor, F_ADD_SEALS, MEMFD_SEALS)
            self.library = ctypes.CDLL(f"/proc/self/fd/{descriptor}")
        except BaseException:
            os.close(descriptor)
            raise
        # Keep this sealed fd alive with the library: dlopen caches path names.
        self._close_descriptor = weakref.finalize(self.library, os.close, descriptor)
        self.library.choose_h3.argtypes = [ctypes.c_uint64]
        self.library.choose_h3.restype = ctypes.c_uint64
        self.weights, self.identity = weights, identity

    def select_quantized(self, ready):
        if type(ready) is not int or not 0 <= ready <= SB:
            raise ValueError("ready must be an integer in [0,2**30]")
        packed = int(self.library.choose_h3(ready))
        index, value = packed & 127, packed >> 7
        if value > self.weights["maximum_coefficient"]:
            raise ArithmeticError("native output exceeds the admitted coefficient bound")
        return {"schema": "hcsn.hia.h3-advisory.v1", "policy_index": index,
                "action": self.weights["actions"][self.weights["root_actions"][index]],
                "expected_utility": value / SW - 1, "packed_native_result": packed,
                "ready_q30": ready, "horizon_decisions": 3,
                "generation_numeric_digest": GENERATION, "native_binding_identity": self.identity,
                "value_abs_error_bound": 1.5 / SW, "effect_authority": "none",
                "advisory": True, "production_adoption": False}

    def select_probability(self, ready):
        if type(ready) not in (float, int) or not math.isfinite(ready) or not 0 <= ready <= 1:
            raise ValueError("ready must be a finite numeric probability, excluding bool")
        ready = float(ready)
        result = self.select_quantized(round(Fraction.from_float(ready) * SB))
        result.update({"ready_probability": ready,
                       "value_abs_error_bound": 1.5 / SW + 1 / SB,
                       "belief_rounding": "nearest Q30, ties to even"})
        return result
