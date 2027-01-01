"""HIA software-binary64 arithmetic for a four-phase belief update.

HIA emits each multiply, add, and normalization division as native integer
instructions with an IEEE-754 binary64 bit ABI. Python validates the probability
contract, transports bits, and iterates over the fixed four-state arrays. The
transition matrix and sensor likelihoods are supplied by the model; this module
neither constructs weights nor adopts a candidate. Linux x86-64 is explicit.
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
PROFILE = "hepta.hcsn.phase4-software-binary64.v1"
HEADER = "hia-asm.v1 hepta.hia.program.v8 hcsn_phase4_binary64_v1"
EXPORTS = "exports(add64,mul64,divide_positive64,pair64,sum4_64)"
PROBABILITY_TOLERANCE = 64 * np.finfo(np.float64).eps


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def scalar_bits(value):
    """Transport one host binary64 value without a numerical conversion."""
    return struct.unpack("=Q", struct.pack("=d", float(value)))[0]


def scalar_value(bits):
    return struct.unpack("=d", struct.pack("=Q", int(bits)))[0]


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
        raise ValueError("HIA compiler differs from the pinned implementation")
    reference = (package / "hia_binary64_r50_reference.hepta").read_bytes()
    if _sha(reference) != REFERENCE_SHA256:
        raise ValueError("HIA binary64 source differs from the pinned reference")
    return assembler, backend, reference


def compile_kernel(hepta_root, output_directory):
    """Compile in a fresh directory; retain source, ELF, and identity receipt.

    The pinned Python HIA compiler verifies Core and directly emits x86-64
    instructions. Its host linker links the generated object. This is neither a
    self-hosted compiler claim nor a deployment or weight-adoption operation.
    """
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("this explicit HIA profile requires Linux x86-64")
    output = Path(output_directory).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError("a fresh empty build directory is required")
    assembler, backend, reference = _compiler(hepta_root)
    lines = reference.decode("ascii").splitlines()
    lines[0], lines[1] = HEADER, EXPORTS
    reference_prefix = "\n".join(lines) + "\n"
    source_file = Path(__file__).with_name("phase_step.hepta")
    source = source_file.read_text(encoding="ascii")
    if not source.startswith(reference_prefix):
        raise ValueError("kernel does not preserve the exact pinned binary64 body")
    destination = output / "phase_step.hepta"
    destination.write_text(source, encoding="ascii")
    checked = assembler.assemble_program(source, source_name=destination.name)
    build = backend.build_program_machine(checked.as_dict(), output / "phase_step.so")
    receipt = {
        "schema": PROFILE,
        "compiler_repository": "TrillionniumFoundation/Hepta",
        "compiler_commit": COMPILER_COMMIT,
        "compiler_implementation_sha256": COMPILER_IMPLEMENTATION,
        "binary64_reference_sha256": REFERENCE_SHA256,
        "source_sha256": _sha(destination.read_bytes()),
        "kernel_python_sha256": _sha(Path(__file__).read_bytes()),
        "abi": "u64 operands/results carrying IEEE-754 binary64 bits",
        "rounding": "round-to-nearest ties-to-even after every operation; no FMA",
        "prediction_order": "((p0*T0j+p1*T1j)+(p2*T2j+p3*T3j))*likelihood[j]",
        "evidence_order": "((weighted[0]+weighted[1])+weighted[2])+weighted[3]",
        "normalization": "positive binary64 division by integer long division and GRS rounding",
        "probability_tolerance": float(PROBABILITY_TOLERANCE),
        "domain": "shape (4,), (4,4), (4,); finite probabilities; normalized prior and rows; positive evidence",
        "claims": {
            "direct_native_arithmetic": True,
            "whole_model_hia_native": False,
            "weight_adoption": False,
            "selfhost_compiler_used": False,
            "sse2_specialization_used": False,
            "backend_refinement_proved": False,
        },
        "build": build,
    }
    (output / "build.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def _probabilities(value, shape, name):
    if np.iscomplexobj(value):
        raise ValueError(f"{name} requires real probabilities")
    try:
        raw = np.asarray(value)
        if raw.dtype.kind not in "fiu":
            raise ValueError(f"{name} requires numeric probabilities")
        array = np.array(raw, dtype=np.float64, order="C", copy=True)
    except (TypeError, OverflowError) as exc:
        raise ValueError(f"invalid {name}") from exc
    if (array.shape != shape or not np.isfinite(array).all()
            or np.any(array < 0) or np.any(array > 1)):
        raise ValueError(f"{name} must have shape {shape} and finite entries in [0,1]")
    array[array == 0] = 0.0  # Canonical positive zero for the native positive ABI.
    return array


class NativePhaseStep:
    """Validated adapter; supplied arrays remain unchanged after every call."""

    def __init__(self, build_directory):
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("this explicit HIA profile requires Linux x86-64")
        directory = Path(build_directory).resolve(strict=True)
        receipt = json.loads((directory / "build.json").read_text())
        source = directory / "phase_step.hepta"
        library = directory / "phase_step.so"
        if (receipt.get("schema") != PROFILE
                or receipt.get("compiler_commit") != COMPILER_COMMIT
                or receipt.get("compiler_implementation_sha256") != COMPILER_IMPLEMENTATION
                or receipt.get("binary64_reference_sha256") != REFERENCE_SHA256
                or _sha(source.read_bytes()) != receipt.get("source_sha256")
                or _sha(Path(__file__).with_name("phase_step.hepta").read_bytes()) != receipt.get("source_sha256")
                or _sha(Path(__file__).read_bytes()) != receipt.get("kernel_python_sha256")
                or _sha(library.read_bytes()) != receipt.get("build", {}).get("artifact_sha256")):
            raise ValueError("HIA build/source/library identity mismatch")
        self.receipt = receipt
        self.library = ctypes.CDLL(str(library))
        for name, arguments in (("add64", 2), ("mul64", 2), ("divide_positive64", 2),
                                ("pair64", 4), ("sum4_64", 4)):
            function = getattr(self.library, name)
            function.argtypes = [ctypes.c_uint64] * arguments
            function.restype = ctypes.c_uint64
            setattr(self, name, function)
        self.calls = 0
        self.updates = 0

    def advance(self, prior, transition, likelihood):
        """Return (posterior, evidence) for prior @ row-stochastic transition.

        Only scalar arithmetic is native. Domain checking, bit transport, and the
        fixed array traversal are hosted. Invalid inputs raise before native work;
        an impossible observation (zero evidence) also raises. Roundoff tolerance
        is explicit and does not silently repair or renormalize supplied inputs.
        """
        p = _probabilities(prior, (4,), "prior")
        matrix = _probabilities(transition, (4, 4), "transition")
        observation = _probabilities(likelihood, (4,), "likelihood")
        if (abs(float(p.sum()) - 1) > PROBABILITY_TOLERANCE
                or np.any(np.abs(matrix.sum(axis=1) - 1) > PROBABILITY_TOLERANCE)):
            raise ValueError("prior and every transition row must sum to one")
        pbits, tbits, lbits = p.view(np.uint64), matrix.view(np.uint64), observation.view(np.uint64)
        weighted = []
        for column in range(4):
            left = self.pair64(int(pbits[0]), int(tbits[0, column]),
                               int(pbits[1]), int(tbits[1, column]))
            right = self.pair64(int(pbits[2]), int(tbits[2, column]),
                                int(pbits[3]), int(tbits[3, column]))
            predicted = self.add64(left, right)
            weighted.append(self.mul64(predicted, int(lbits[column])))
        evidence_bits = self.sum4_64(*weighted)
        evidence = scalar_value(evidence_bits)
        self.calls += 17
        if not np.isfinite(evidence) or not 0 < evidence <= 1 + PROBABILITY_TOLERANCE:
            raise ValueError("observation evidence must be positive and at most one")
        result = np.array([self.divide_positive64(value, evidence_bits)
                           for value in weighted], dtype=np.uint64).view(np.float64)
        self.calls += 4
        if (not np.isfinite(result).all() or np.any(result < 0) or np.any(result > 1)
                or abs(float(result.sum()) - 1) > PROBABILITY_TOLERANCE):
            raise ArithmeticError("native posterior violates its probability contract")
        self.updates += 1
        return result, evidence
