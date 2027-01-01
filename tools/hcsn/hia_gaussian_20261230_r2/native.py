"""HIA-owned bounded Gaussian CDF and derivative; host owns scalar bit transport."""

import ctypes
import hashlib
import json
import math
from numbers import Real
from pathlib import Path
import platform
import struct

from ..leased_stem_20261230.hia_kernel import (
    COMPILER_COMMIT, COMPILER_IMPLEMENTATION, REFERENCE_SHA256, _compiler)
from .coefficients import construct


PROFILE = "hepta.hcsn.gaussian-taylor-software-binary64.v1"
EXPORTS = ("gaussian_cdf64", "gaussian_cdf_derivative64")


def bits(value):
    return struct.unpack("=Q", struct.pack("=d", value))[0]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_text(reference, table):
    lines = reference.decode("ascii").splitlines()
    lines[0] = "hia-asm.v1 hepta.hia.program.v8 hcsn_gaussian_taylor_binary64_v1"
    lines[1] = "exports(" + ",".join(EXPORTS) + ")"
    for derivative, prefix in ((False, "tail"), (True, "density")):
        for row in table["rows"]:
            name = f"{prefix}_{row['index']}"
            field = "derivative_coefficients_hex" if derivative else "cdf_coefficients_hex"
            coefficients = [float.fromhex(a) for a in row[field]]
            lines += [f"fn {name}(x:u64) -> (u64) effects(read,write,trap) entry(b0)",
                      "block b0(x:u64)",
                      f'  center:u64 = const() {{"value":{bits(-row["center"])}}}',
                      '  t:u64 = call(x,center) {"function":"add64"}',
                      f'  p0:u64 = const() {{"value":{bits(coefficients[-1])}}}']
            for index, coefficient in enumerate(reversed(coefficients[:-1]), 1):
                lines += [f'  m{index}:u64 = call(p{index-1},t) {{"function":"mul64"}}',
                          f'  c{index}:u64 = const() {{"value":{bits(coefficient)}}}',
                          f'  p{index}:u64 = call(m{index},c{index}) {{"function":"add64"}}']
            lines += [f"  ret(p{len(coefficients)-1})", "end"]
        lines += [f"fn {prefix}_dispatch(x0:u64) -> (u64) effects(read,write,trap) entry(b0)"]
        for index in range(8):
            lines += [f"block b{index}(x{index}:u64)"]
            if index < 7:
                lines += [f'  bound{index}:u64 = const() {{"value":{bits(float(index+1))}}}',
                          f"  lower{index}:bool = compare.lt(x{index},bound{index})",
                          f"  branch lower{index} r{index}(x{index}) b{index+1}(x{index})"]
            else:
                lines += [f"  jump r{index}(x{index})"]
            lines += [f"block r{index}(y{index}:u64)",
                      f'  result{index}:u64 = call(y{index}) {{"function":"{prefix}_{index}"}}',
                      f"  ret(result{index})"]
        lines += ["end"]
    for export, prefix in zip(EXPORTS, ("tail", "density")):
        lines += [f"fn {export}(x:u64) -> (u64) effects(read,write,trap) entry(b0)",
                  "block b0(x:u64)",
                  '  mask:u64 = const() {"value":9223372036854775807}',
                  "  magnitude:u64 = bit.and(x,mask)",
                  f'  maximum:u64 = const() {{"value":{bits(8.)}}}',
                  "  admitted:u64 = int.sub.checked(maximum,magnitude)",
                  f'  q:u64 = call(magnitude) {{"function":"{prefix}_dispatch"}}']
        if prefix == "tail":
            lines += ['  signmask:u64 = const() {"value":9223372036854775808}',
                      "  sign:u64 = bit.and(x,signmask)",
                      '  zero:u64 = const() {"value":0}',
                      "  negative:bool = compare.ne(sign,zero)",
                      "  branch negative b1(q) b2(q)",
                      "block b1(answer:u64)", "  ret(answer)",
                      "block b2(tail:u64)",
                      '  signbit:u64 = const() {"value":9223372036854775808}',
                      "  negtail:u64 = bit.xor(tail,signbit)",
                      f'  one:u64 = const() {{"value":{bits(1.)}}}',
                      '  cdf:u64 = call(one,negtail) {"function":"add64"}',
                      "  ret(cdf)"]
        else:
            lines += ["  ret(q)"]
        lines += ["end"]
    return "\n".join(lines) + "\n"


def compile_kernel(hepta_root, output_directory):
    """Verify complete Core and emit a fresh shared ELF using the pinned backend."""
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("Linux x86-64 research execution profile required")
    output = Path(output_directory).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any((output / name).exists() for name in ("gaussian.hepta", "gaussian.so", "build.json")):
        raise FileExistsError("fresh build directory required")
    assembler, backend, reference = _compiler(hepta_root)
    table = construct()
    source = source_text(reference, table)
    (output / "gaussian.hepta").write_text(source, encoding="ascii")
    (output / "COEFFICIENTS.json").write_text(json.dumps(table, indent=2) + "\n")
    checked = assembler.assemble_program(source, source_name="gaussian.hepta")
    build = backend.build_program_machine(checked.as_dict(), output / "gaussian.so")
    receipt = dict(schema=PROFILE, compiler_commit=COMPILER_COMMIT,
                   compiler_implementation_sha256=COMPILER_IMPLEMENTATION,
                   binary64_reference_sha256=REFERENCE_SHA256,
                   source_sha256=sha(source.encode("ascii")),
                   coefficients_sha256=sha((output / "COEFFICIENTS.json").read_bytes()),
                   native_adapter_sha256=sha(Path(__file__).read_bytes()),
                   domain=[-8., 8.], abi="u64 carries IEEE binary64 bits",
                   arithmetic="software binary64 nearest ties-to-even after every add/multiply",
                   native_operations="range admission, segment selection, polynomial CDF and derivative",
                   host_operations="offline constants/compiler/linker, array iteration, bit transport",
                   build=build, backend_refinement_proved=False,
                   cdf_error_bound=table["cdf_uniform_absolute_bound"],
                   derivative_error_bound=table["derivative_uniform_absolute_bound"])
    (output / "build.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


class NativeGaussian:
    """Load a source-bound native Gaussian primitive without a host CDF fallback."""

    def __init__(self, build_directory):
        directory = Path(build_directory).resolve(strict=True)
        self.receipt = json.loads((directory / "build.json").read_text())
        if (self.receipt.get("schema") != PROFILE
                or self.receipt.get("compiler_implementation_sha256") != COMPILER_IMPLEMENTATION
                or sha((directory / "gaussian.hepta").read_bytes()) != self.receipt.get("source_sha256")
                or sha((directory / "COEFFICIENTS.json").read_bytes()) != self.receipt.get("coefficients_sha256")
                or sha((directory / "gaussian.so").read_bytes()) != self.receipt["build"].get("artifact_sha256")):
            raise ValueError("Gaussian source, constants or native artifact identity mismatch")
        self.library = ctypes.CDLL(str(directory / "gaussian.so"))
        self.functions = [getattr(self.library, name) for name in EXPORTS]
        for function in self.functions:
            function.argtypes = [ctypes.c_uint64]
            function.restype = ctypes.c_uint64
        self.calls = [0, 0]

    def evaluate(self, x, derivative=False):
        if not isinstance(x, Real) or not math.isfinite(x) or abs(x) > 8:
            raise ValueError("real finite Gaussian argument in [-8,8] required")
        index = int(derivative)
        result = self.functions[index](bits(float(x)))
        self.calls[index] += 1
        return struct.unpack("=d", struct.pack("=Q", result))[0]
