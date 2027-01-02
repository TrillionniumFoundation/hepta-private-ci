"""HIA-native triangular affine state arithmetic with a binary64 bit ABI.

The pinned HIA software add/multiply implementation rounds each operation to
nearest, ties to even, including subnormals. No Q24 conversion, FMA, or
reassociation is used. Python owns array iteration and bit transport; coefficient
construction, the encoder, matrix projections, and readout are outside this
kernel. This is an explicit Linux x86-64 research profile.
"""

import ctypes
import hashlib
import importlib
import inspect
import json
from pathlib import Path
import platform
import struct
import sys

import numpy as np


COMPILER_COMMIT = "809f3523b585a33f2229db941de052cce9b35be8"
COMPILER_IMPLEMENTATION = "9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991"
REFERENCE_SHA256 = "84d11836231c5d07eed4fb1ccd029e48d4c9b8d7981f9503511b8b7626b637ae"
PROFILE = "hepta.hcsn.triangular-affine-software-binary64.v1"
COEFFICIENT_NAMES = ("db", "g", "rb", "da", "ra")

HIA_EXTENSION = '''fn finite64(v0:u64) -> (u64) effects(read,write,trap) entry(b0)
block b0(v0:u64)
  v1:u64 = const() {"value":9223372036854775807}
  v2:u64 = bit.and(v0,v1)
  v3:u64 = const() {"value":9218868437227405311}
  v4:u64 = int.sub.checked(v3,v2)
  ret(v0)
end
fn renewal_boundary64(v0:u64,v1:u64,v2:u64,v3:u64,v4:u64) -> (u64) effects(read,write,trap) entry(b0)
block b0(v0:u64,v1:u64,v2:u64,v3:u64,v4:u64)
  v5:u64 = call(v0) {"function":"finite64"}
  v6:u64 = call(v1) {"function":"finite64"}
  v7:u64 = call(v2) {"function":"finite64"}
  v8:u64 = call(v3) {"function":"finite64"}
  v9:u64 = call(v4) {"function":"finite64"}
  v10:u64 = call(v7,v5) {"function":"mul64"}
  v11:u64 = call(v8,v6) {"function":"mul64"}
  v12:u64 = call(v10,v11) {"function":"add64"}
  v13:u64 = call(v12,v9) {"function":"add64"}
  v14:u64 = call(v13) {"function":"finite64"}
  ret(v14)
end
fn renewal_ready64(v0:u64,v1:u64,v2:u64) -> (u64) effects(read,write,trap) entry(b0)
block b0(v0:u64,v1:u64,v2:u64)
  v3:u64 = call(v0) {"function":"finite64"}
  v4:u64 = call(v1) {"function":"finite64"}
  v5:u64 = call(v2) {"function":"finite64"}
  v6:u64 = call(v4,v3) {"function":"mul64"}
  v7:u64 = call(v6,v5) {"function":"add64"}
  v8:u64 = call(v7) {"function":"finite64"}
  ret(v8)
end
'''


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _compiler(root):
    root = Path(root).resolve(strict=True)
    package = root / "hepta"
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    assembler = importlib.import_module("hepta.hia_agent_assembly")
    backend = importlib.import_module("hepta.hia_program_native")
    for module in (assembler, backend):
        if Path(inspect.getfile(module)).resolve().parent != package:
            raise ValueError("another HIA checkout is already imported")
    if backend._implementation_hash() != COMPILER_IMPLEMENTATION:
        raise ValueError("HIA compiler implementation differs from the pinned profile")
    reference = (package / "hia_binary64_r50_reference.hepta").read_bytes()
    if _sha(reference) != REFERENCE_SHA256:
        raise ValueError("HIA binary64 reference source differs from the pinned profile")
    return assembler, backend, reference


def compile_kernel(hepta_root, output_directory):
    """Compile immutable HIA source to a fresh shared ELF and retain the receipt.

    HIA's Python compiler verifies Core and emits x86-64 instructions directly.
    The C driver links its generated object only. No production selection or
    remote worker is involved.
    """
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("this explicit kernel profile requires Linux x86-64")
    output = Path(output_directory).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any((output / name).exists() for name in ("affine_step.hepta", "affine_step.so", "build.json")):
        raise FileExistsError("a fresh HIA build destination is required")
    assembler, backend, reference = _compiler(hepta_root)
    lines = reference.decode("ascii").splitlines()
    lines[0] = "hia-asm.v1 hepta.hia.program.v8 hcsn_triangular_affine_binary64_v1"
    lines[1] = "exports(renewal_boundary64,renewal_ready64)"
    source = "\n".join(lines) + "\n" + HIA_EXTENSION
    source_path = output / "affine_step.hepta"
    source_path.write_text(source, encoding="ascii")
    checked = assembler.assemble_program(source, source_name=source_path.name)
    build = backend.build_program_machine(checked.as_dict(), output / "affine_step.so")
    receipt = {
        "schema": PROFILE,
        "compiler_repository": "TrillionniumFoundation/Hepta",
        "compiler_commit": COMPILER_COMMIT,
        "compiler_implementation_sha256": COMPILER_IMPLEMENTATION,
        "binary64_reference_sha256": REFERENCE_SHA256,
        "source_sha256": _sha(source_path.read_bytes()),
        "kernel_python_sha256": _sha(Path(__file__).read_bytes()),
        "abi": "u64 arguments and u64 result carrying IEEE-754 binary64 bits",
        "rounding": "binary64 round-to-nearest ties-to-even after each multiply/add; no FMA",
        "boundary_order": "add64(add64(mul64(db,b),mul64(g,a)),rb)",
        "ready_order": "add64(mul64(da,a),ra)",
        "domain": "finite inputs and finite result; violations abort in native code",
        "host_adapter_domain": "each input absolute value <= 8, preventing intermediate overflow",
        "claims": {
            "direct_native_arithmetic": True,
            "whole_model_hia_native": False,
            "selfhost_compiler_used": False,
            "sse2_specialization_used": False,
            "q24_quantization_used": False,
            "backend_refinement_proved": False,
        },
        "build": build,
    }
    (output / "build.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


class NativeAffineStep:
    """Array adapter for two native exports; arrays are not modified in place."""

    def __init__(self, build_directory):
        directory = Path(build_directory).resolve(strict=True)
        receipt = json.loads((directory / "build.json").read_text())
        source = directory / "affine_step.hepta"
        library = directory / "affine_step.so"
        if (receipt.get("schema") != PROFILE
                or receipt.get("compiler_commit") != COMPILER_COMMIT
                or receipt.get("compiler_implementation_sha256") != COMPILER_IMPLEMENTATION
                or _sha(source.read_bytes()) != receipt.get("source_sha256")
                or _sha(library.read_bytes()) != receipt.get("build", {}).get("artifact_sha256")):
            raise ValueError("HIA build/source/library identity mismatch")
        self.receipt = receipt
        self.library = ctypes.CDLL(str(library))
        self.boundary = self.library.renewal_boundary64
        self.boundary.argtypes = [ctypes.c_uint64] * 5
        self.boundary.restype = ctypes.c_uint64
        self.ready = self.library.renewal_ready64
        self.ready.argtypes = [ctypes.c_uint64] * 3
        self.ready.restype = ctypes.c_uint64
        self.calls = 0

    def step(self, boundary, ready, coefficients):
        """Return (b_next, a_next) with exact common shape and finite inputs.

        This interface accepts bounded arithmetic operands, not a state model:
        nonnegative coefficients, row sums, and HCSN invariants are the caller's
        declared model conditions. Values are converted to F64 before transport.
        """
        values = [boundary, ready] + [coefficients[name] for name in COEFFICIENT_NAMES]
        arrays = []
        for value in values:
            if np.iscomplexobj(value):
                raise ValueError("real binary64 arrays required")
            array = np.asarray(value, dtype=np.float64)
            if array.size == 0 or not np.isfinite(array).all() or np.any(np.abs(array) > 8):
                raise ValueError("nonempty finite operands bounded by 8 required")
            arrays.append(np.ascontiguousarray(array))
        shape = arrays[0].shape
        if any(array.shape != shape for array in arrays[1:]):
            raise ValueError("all state and coefficient arrays must have exactly equal shapes")
        bits = [array.reshape(-1).view(np.uint64) for array in arrays]
        b, a, db, g, rb, da, ra = bits
        next_b = np.empty(len(b), dtype=np.uint64)
        next_a = np.empty(len(b), dtype=np.uint64)
        for index in range(len(b)):
            next_b[index] = self.boundary(int(b[index]), int(a[index]), int(db[index]), int(g[index]), int(rb[index]))
            next_a[index] = self.ready(int(a[index]), int(da[index]), int(ra[index]))
        self.calls += 2 * len(b)
        return next_b.view(np.float64).reshape(shape), next_a.view(np.float64).reshape(shape)


def scalar_bits(value):
    """Exact host transport helper for independent native test callers."""
    return struct.unpack("=Q", struct.pack("=d", float(value)))[0]
