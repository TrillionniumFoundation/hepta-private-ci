"""One borrowed FFI call for the complete fixed four-phase numerical recurrence.

The Python adapter transports bits and verifies identities/results. Native HIA
consumes the 17 F32 parameter words and performs all transition, observation,
normalization and forecast arithmetic. Owner/journal/admission are outside this
pure numerical ABI. The separate scalar native.py profile remains unchanged.
"""

import ctypes
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import platform
import struct
import traceback

from . import native
from .native_full_codegen import generate_source


PROFILE = "hepta.hcsn.phase4-full-software-binary64.v1"
PROTOCOL_SHA256 = "6a275e93dc8ea0e42ca030d2bad0338477501fcff035a7cc5fcd457b5dbfabc6"
SOURCE_FILES = ("native_full.py", "native_full_ssa.py", "native_full_math.py",
                "native_full_codegen.py", "native_full_PROTOCOL_V1.md", "phase_step.hepta", "native.py")
INPUT_BYTES, OUTPUT_BYTES = 200, 72


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_manifest():
    directory = Path(__file__).parent
    return {name: sha((directory / name).read_bytes()) for name in SOURCE_FILES}


def compile_kernel(hepta_root, output_directory):
    """Freeze source, assemble and compile in a new directory; retain failures."""
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("this independent profile requires Linux x86-64")
    output = Path(output_directory).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError("a fresh empty build directory is required")
    manifest = source_manifest()
    if manifest["native_full_PROTOCOL_V1.md"] != PROTOCOL_SHA256:
        raise ValueError("the frozen qualification protocol changed")
    source = generate_source()
    (output / "phase_full_step.hepta").write_text(source, encoding="ascii")
    frozen = {"schema": PROFILE, "sources": manifest,
              "generated_hia_sha256": sha(source.encode("ascii")),
              "compiler_commit": native.COMPILER_COMMIT,
              "compiler_implementation_sha256": native.COMPILER_IMPLEMENTATION}
    (output / "SOURCE_FREEZE.json").write_text(json.dumps(frozen, indent=2) + "\n")
    try:
        assembler, backend, _reference = native._compiler(hepta_root)
        checked = assembler.assemble_program(source, source_name="phase_full_step.hepta")
        core = json.dumps(checked.as_dict(), sort_keys=True, separators=(",", ":")).encode()
        (output / "phase_full_step.core.json").write_bytes(core)
        build = backend.build_program_machine(checked.as_dict(), output / "phase_full_step.so",
                                             foreign_buffer_exports=(("phase_full_step", 256),))
        identity = dict(frozen, core_sha256=sha(core),
                        binary64_reference_sha256=native.REFERENCE_SHA256,
                        elf_sha256=build["artifact_sha256"],
                        abi={"input_bytes": INPUT_BYTES, "output_bytes": OUTPUT_BYTES,
                             "maximum_extent": 256, "word_order": "little-endian",
                             "entry": "phase_full_step", "ffi_calls_per_step": 1})
        identity_bytes = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
        receipt = dict(identity, source_runtime_identity=sha(identity_bytes), build=build,
                       claims={"whole_numeric_recurrence_native": True,
                               "source_compiler_self_hosted": False,
                               "sse2_specialization": False, "owner_integration": False,
                               "backend_refinement_proved": False,
                               "historical_scalar_qualification_inherited": False})
        (output / "build.json").write_text(json.dumps(receipt, indent=2) + "\n")
        return receipt
    except BaseException:
        (output / "BUILD_FAILURE.txt").write_text(traceback.format_exc())
        raise


@dataclass(frozen=True)
class FullResult:
    posterior: tuple
    evidence: float
    forecast: tuple


def input_words(prior, parameter_words, observation_codes, elapsed_micros, horizon_micros):
    """Only bit transport: actual parameters are integer F32 words, not decimals."""
    if len(prior) != 4 or len(parameter_words) != 17 or len(observation_codes) != 2:
        raise ValueError("expected 4 prior, 17 parameter and 2 observation words")
    values = [struct.unpack("<Q", struct.pack("<d", float(value)))[0] for value in prior]
    values += list(parameter_words) + list(observation_codes) + [elapsed_micros, horizon_micros]
    if any(type(value) is not int or not 0 <= value < 2 ** 64 for value in values):
        raise ValueError("all transported words must be unsigned 64-bit integers")
    return values


class NativeFullPhaseStep:
    def __init__(self, build_directory):
        directory = Path(build_directory).resolve(strict=True)
        receipt = json.loads((directory / "build.json").read_text())
        identity = {key: value for key, value in receipt.items()
                    if key not in ("source_runtime_identity", "build", "claims")}
        encoded = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
        if (receipt.get("schema") != PROFILE or receipt.get("sources") != source_manifest()
                or receipt.get("compiler_commit") != native.COMPILER_COMMIT
                or receipt.get("compiler_implementation_sha256") != native.COMPILER_IMPLEMENTATION
                or receipt.get("binary64_reference_sha256") != native.REFERENCE_SHA256
                or sha(encoded) != receipt.get("source_runtime_identity")
                or sha((directory / "phase_full_step.hepta").read_bytes()) != receipt.get("generated_hia_sha256")
                or sha((directory / "phase_full_step.core.json").read_bytes()) != receipt.get("core_sha256")
                or sha((directory / "phase_full_step.so").read_bytes()) != receipt.get("elf_sha256")):
            raise ValueError("full HIA source/build/runtime identity mismatch")
        self.receipt = receipt
        self.library = ctypes.CDLL(str(directory / "phase_full_step.so"))
        self.entry = self.library.phase_full_step
        self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64]
        self.entry.restype = ctypes.c_uint64
        self.physical_calls = self.accepted_calls = self.rejected_calls = 0

    def call_buffers(self, input_pointer, input_length, output_pointer, output_length):
        """Caller must own live allocations; the native wrapper validates ranges."""
        self.physical_calls += 1
        status = int(self.entry(input_pointer, input_length, output_pointer, output_length))
        if status:
            self.rejected_calls += 1
        else:
            self.accepted_calls += 1
        return status

    def step(self, prior, parameter_words, observation_codes, elapsed_micros, horizon_micros):
        words = input_words(prior, parameter_words, observation_codes, elapsed_micros, horizon_micros)
        raw = struct.pack("<25Q", *words)
        source = ctypes.create_string_buffer(raw, INPUT_BYTES)
        destination = ctypes.create_string_buffer(b"\xa5" * OUTPUT_BYTES, OUTPUT_BYTES)
        status = self.call_buffers(source, INPUT_BYTES, destination, OUTPUT_BYTES)
        if source.raw != raw:
            raise ArithmeticError("native call modified its immutable input")
        if status:
            if destination.raw != b"\xa5" * OUTPUT_BYTES:
                raise ArithmeticError("rejected call wrote output bytes")
            raise ValueError(f"native rejection: ABI={status >> 32}, Core={status & 0xffffffff}")
        result = struct.unpack("<9d", destination.raw)
        posterior, evidence, forecast = result[:4], result[4], result[5:]
        for values in (posterior, forecast):
            if any(not math.isfinite(value) or value < 0 or value > 1 for value in values):
                raise ArithmeticError("native result violates its probability domain")
            if abs(sum(values) - 1) > 1e-12:
                raise ArithmeticError("native result violates its mass contract")
        if not math.isfinite(evidence) or not 0 < evidence <= 1 + 1e-12:
            raise ArithmeticError("native evidence violates its domain")
        return FullResult(posterior, evidence, forecast)
