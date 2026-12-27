"""Pinned HIA local-PMF action selector; no global/statistical authority is granted."""
import ctypes
import fcntl
import hashlib
from fractions import Fraction
import math
import struct
import os
from pathlib import Path
import platform
import re

class NativeLocalFOSD:
    def __init__(self, native_path, expected_sha256):
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise RuntimeError("requires Linux x86-64 SysV scalar ABI")
        if not isinstance(expected_sha256, str) or re.fullmatch("[0-9a-f]{64}", expected_sha256) is None:
            raise ValueError("an exact retained ELF digest is required")
        self.path = str(Path(native_path).resolve())
        raw = Path(native_path).read_bytes()
        self.sha256 = hashlib.sha256(raw).hexdigest()
        if self.sha256 != expected_sha256:
            raise ValueError("native image identity mismatch")
        self._fd = os.memfd_create("hia-local-fosd-selector", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        self._closed = False
        self.calls = 0
        try:
            offset = 0
            while offset < len(raw):
                offset += os.write(self._fd, raw[offset:])
            seals = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
            fcntl.fcntl(self._fd, fcntl.F_ADD_SEALS, seals)
            if fcntl.fcntl(self._fd, fcntl.F_GET_SEALS) != seals:
                raise RuntimeError("native image was not sealed")
            self._library = ctypes.CDLL(f"/proc/self/fd/{self._fd}")
            self._gate = self._library.wsp_local_fosd_select
            self._gate.argtypes = [ctypes.c_uint64] * 5
            self._gate.restype = ctypes.c_uint64
        except BaseException:
            self.close()
            raise

    def select_words(self, parent_action, candidate_action, cdf_margin_lower_word,
                     mean_gain_lower_word, model_proof_scope):
        if self._closed:
            raise RuntimeError("native selector is closed")
        arguments = (parent_action, candidate_action, cdf_margin_lower_word,
                     mean_gain_lower_word, model_proof_scope)
        if any(type(value) is not int or not 0 <= value < (1 << 64) for value in arguments):
            raise ValueError("all five ABI inputs must be exact u64 words")
        result = int(self._gate(*arguments))
        self.calls += 1
        return result

    def select_exact(self, parent_action, candidate_action, cdf_margin_lower,
                     mean_gain_lower, model_proof_scope):
        return self.select_words(parent_action, candidate_action,
                                 lower_bound_word(cdf_margin_lower),
                                 lower_bound_word(mean_gain_lower), model_proof_scope)

    def close(self):
        if not self._closed:
            os.close(self._fd)
            self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

def lower_bound_word(value):
    """Round an exact Fraction/integer down; never accept an already-rounded float."""
    if not isinstance(value, Fraction) and type(value) is not int:
        raise TypeError("an exact Fraction or integer is required")
    exact = Fraction(value)
    approximate = float(exact)
    if not math.isfinite(approximate):
        raise ValueError("no finite binary64 lower transport")
    if Fraction.from_float(approximate) > exact:
        approximate = math.nextafter(approximate, -math.inf)
    if not math.isfinite(approximate) or Fraction.from_float(approximate) > exact:
        raise ValueError("conservative lower transport could not be established")
    return struct.unpack("<Q", struct.pack("<d", approximate))[0]
