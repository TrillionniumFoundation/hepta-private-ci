"""Read-only binding of the previously qualified HIA ELF; no code generation."""

import ctypes
from dataclasses import dataclass
import hashlib
import importlib
import json
from pathlib import Path
import sys
import numpy as np

Q = 1 << 24
EXPECTED_ELF = "7ced68bc184b54839708d65b471b3f003ce2a3efc637ef14469635bed77be529"


@dataclass(frozen=True)
class Block:
    rows: np.ndarray
    columns: np.ndarray
    weights: object
    byte_count: int
    weight_digest: str


class NativeBridge:
    def __init__(self, native_directory, parent_repository):
        folder = Path(native_directory)
        self.identity = json.loads((folder / "build.json").read_text())
        elf = folder / "hcsn_state_readout.so"
        if hashlib.sha256(elf.read_bytes()).hexdigest() != EXPECTED_ELF or self.identity["elf_sha256"] != EXPECTED_ELF:
            raise ValueError("the qualified HIA ELF identity is required")
        sys.path.insert(0, str(parent_repository))
        try:
            native = importlib.import_module("tools.hcsn.stem_cell_20261229.native")
            self.dynamics = importlib.import_module("tools.hcsn.stem_cell_20261229.dynamics")
        finally:
            sys.path.remove(str(parent_repository))
        self.owner = native.NativeHCSN.__new__(native.NativeHCSN)
        self.owner.library = ctypes.CDLL(str(elf))
        self.library = self.owner.library
        self.library.renewal_step.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                                             ctypes.c_size_t, ctypes.c_size_t]
        self.library.dense_readout.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                                              ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
                                              ctypes.c_size_t, ctypes.c_size_t]
        self.library.renewal_step.restype = self.library.dense_readout.restype = ctypes.c_uint64
        self.library.lowpass_q24.argtypes = [ctypes.c_int64] * 3
        self.library.lowpass_q24.restype = ctypes.c_int64
        self.calls = {"renewal_step": 0, "dense_readout": 0, "lowpass_q24": 0}
        self.log = []
        self.owner._observe = self.observe

    def observe(self, kernel, status, source_bytes, output_bytes, **shape):
        self.calls[kernel] += 1
        self.log.append(dict(kernel=kernel, status=int(status), **shape,
                             input_sha256=hashlib.sha256(source_bytes).hexdigest(),
                             output_sha256=hashlib.sha256(output_bytes).hexdigest()))
        if status != 0:
            raise ArithmeticError(f"HIA {kernel} returned status {status}")

    def prepare(self, packed, rows, columns):
        packed = np.asarray(packed, dtype="<i8")
        if packed.shape != (len(rows), len(columns) + 1) or not 1 <= len(rows) <= 256 or not 1 <= len(columns) <= 512:
            raise ValueError("invalid dense-block shape")
        if packed.nbytes > 1 << 20:
            raise ValueError("block exceeds qualified borrowed-buffer extent")
        # Every input is Boolean Q24. This exact sufficient bound is checked
        # before FFI and includes bias*Q, for every possible Boolean input.
        for row in packed:
            if sum(abs(int(v)) for v in row) * Q >= 1 << 63:
                raise ValueError("signed-i64 accumulation bound exceeded")
        raw = packed.tobytes()
        return Block(np.asarray(rows), np.asarray(columns), ctypes.create_string_buffer(raw, len(raw)),
                     len(raw), hashlib.sha256(raw).hexdigest())

    def affine(self, block, features):
        selected = np.asarray(features[block.columns], dtype="<i8")
        if np.any((selected != 0) & (selected != Q)):
            raise ValueError("compiled Boolean layer requires exact 0/Q inputs")
        raw = selected.tobytes()
        x = ctypes.create_string_buffer(raw, len(raw))
        out = ctypes.create_string_buffer(len(block.rows) * 8)
        status = self.library.dense_readout(block.weights, block.byte_count, x, len(raw), out,
                                           len(out), len(block.rows), len(block.columns))
        self.observe("dense_readout", status, bytes.fromhex(block.weight_digest) + raw, out.raw,
                     rows=len(block.rows), columns=len(block.columns),
                     weights_sha256=block.weight_digest, input_digest_format="weight_digest_bytes || feature_bytes")
        return np.frombuffer(out.raw, dtype="<i8").copy()

    def save_log(self, path):
        Path(path).write_text(json.dumps(dict(elf_sha256=EXPECTED_ELF, counts=self.calls, calls=self.log),
                                        indent=2) + "\n")
