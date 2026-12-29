"""Read-only binding of the original qualified HIA ELF and frozen Python ABI."""
import ctypes
import hashlib
import json
from pathlib import Path

from tools.hcsn.stem_cell_20261229.native import NativeHCSN


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class PinnedNative(NativeHCSN):
    def __init__(self, artifact, log_dir, bindings):
        artifact = Path(artifact)
        for name, expected in bindings.items():
            if sha(artifact / name) != expected:
                raise ValueError(f"native input binding mismatch: {name}")
        self.directory = Path(log_dir)
        self.directory.mkdir(parents=True, exist_ok=False)
        self.identity = json.loads((artifact / "build.json").read_text())
        if self.identity["elf_sha256"] != bindings["hcsn_state_readout.so"]:
            raise ValueError("native identity mismatch")
        self.library = ctypes.CDLL(str(artifact / "hcsn_state_readout.so"))
        self.library.renewal_step.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                                            ctypes.c_size_t, ctypes.c_size_t]
        self.library.renewal_step.restype = ctypes.c_uint64
        self.library.dense_readout.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
            ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t]
        self.library.dense_readout.restype = ctypes.c_uint64
        self.library.lowpass_q24.argtypes = [ctypes.c_int64] * 3
        self.library.lowpass_q24.restype = ctypes.c_int64
        self.native_calls = {"renewal_step": 0, "dense_readout": 0, "lowpass_q24": 0}
        self.observations = []
