"""Versioned Q38 carry Core build and checked integer-only FFI wrapper."""

import ctypes
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
from .core import Q, S, core_program

PIN = "11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc"


def build(directory, compiler):
    directory, compiler = Path(directory), Path(compiler).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    commit = subprocess.run(["git", "-C", str(compiler), "rev-parse", "HEAD"],
                            check=True, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(compiler), "diff", "--name-only", "HEAD", "--", "hepta", "docs"],
                           check=True, capture_output=True, text=True).stdout.strip()
    if commit != PIN or dirty:
        raise ValueError("fixed unchanged HIA compiler required")
    now = time.perf_counter()
    sys.path.insert(0, str(compiler))
    try:
        verifier = importlib.import_module("hepta.hia_program")
        emitter = importlib.import_module("hepta.hia_program_native")
        assembly = importlib.import_module("hepta.hia_agent_assembly")
    finally:
        sys.path.remove(str(compiler))
    if Path(emitter.__file__).resolve().parent.parent != compiler:
        raise ValueError("already imported another HIA implementation")
    core = core_program()
    checked = verifier.verify_program(core)
    image = emitter.emit_program_machine(checked, foreign_buffer_exports=(("positive_affine_carry_q38", 1 << 20),))
    target = directory / "hcsn_positive_affine_carry_q38.so"
    receipt = emitter.compile_program_machine(image, program=checked, output=target, linker="ld")
    (directory / "core.json").write_text(json.dumps(core, indent=2) + "\n")
    (directory / "core.hepta").write_text(assembly.render_assembly(checked))
    identity = dict(schema="hepta.hcsn.positive-affine-carry-q38.v2", compiler_commit=PIN,
                    state_scale=Q, coefficient_scale=S, state_coordinates=20, carry_coordinates=20,
                    input_coordinates=32, coefficient_columns=["col0", "col1", "c0", "c1", "constant"],
                    core_sha256=checked.sha256, elf_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                    build_seconds=time.perf_counter() - now, native_refinement_proved=False, build=receipt)
    (directory / "build.json").write_text(json.dumps(identity, indent=2) + "\n")
    return identity


class CarryNative:
    def __init__(self, directory):
        directory = Path(directory)
        self.identity = json.loads((directory / "build.json").read_text())
        target = directory / "hcsn_positive_affine_carry_q38.so"
        if hashlib.sha256(target.read_bytes()).hexdigest() != self.identity["elf_sha256"]:
            raise ValueError("Q38 carry artifact identity mismatch")
        self.library = ctypes.CDLL(str(target))
        self.library.positive_affine_carry_q38.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 4
        self.library.positive_affine_carry_q38.restype = ctypes.c_uint64
        self.calls = []

    def step(self, inputs, coefficients, carry):
        # Preserve Python element types before NumPy could coerce a mixed
        # bool/int sequence to an integer dtype. Previously that hid booleans.
        arrays = [np.asarray(v, dtype=object) for v in (inputs, coefficients, carry)]
        for array in arrays:
            for value in array.flat:
                if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                    raise ValueError("native Q38 fields must be integers, excluding booleans")
                if not -(1 << 63) <= int(value) < (1 << 63):
                    raise ValueError("native Q38 integer exceeds signed i64")
        inputs, coefficients, carry = [np.asarray(v, dtype="<i8") for v in arrays]
        if inputs.shape != (32,) or coefficients.shape != (20, 5) or carry.shape != (20,):
            raise ValueError("expected inputs[32], coefficients[20,5], carry[20]")
        if np.any(inputs < 0) or np.any(inputs > Q) or np.any(carry < 0) or np.any(carry >= S):
            raise ValueError("Q24 input or Q38 carry domain exceeded")
        if np.any(coefficients[:, :2] < 0) or np.any(coefficients[:, :2] >= 32):
            raise ValueError("coefficient input index outside the immutable input buffer")
        for row in coefficients[:, 2:]:
            if any(int(v) < 0 for v in row) or sum(map(int, row)) > S:
                raise ValueError("nonnegative row coefficient budget exceeds S")
        cb, xb, rb = coefficients.tobytes(), inputs.tobytes(), carry.tobytes()
        cbuf, xbuf, rbuf = (ctypes.create_string_buffer(v, len(v)) for v in (cb, xb, rb))
        output = ctypes.create_string_buffer(20 * 8)
        status = int(self.library.positive_affine_carry_q38(cbuf, len(cb), xbuf, len(xb),
                                                         output, 20 * 8, rbuf, len(rb)))
        self.calls.append(dict(status=status, input_sha256=hashlib.sha256(cb + xb + rb).hexdigest(),
                               output_sha256=hashlib.sha256(output.raw + rbuf.raw).hexdigest()))
        if status != 0:
            raise ArithmeticError(f"Q38 carry native status {status}")
        new_state = np.frombuffer(output.raw, dtype="<i8").copy()
        new_carry = np.frombuffer(rbuf.raw, dtype="<i8").copy()
        if np.any(new_state < 0) or np.any(new_state > Q) or np.any(new_carry < 0) or np.any(new_carry >= S):
            raise ArithmeticError("Q38 carry native outputs escaped their declared domain")
        return new_state, new_carry
