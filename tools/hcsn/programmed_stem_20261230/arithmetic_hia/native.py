"""Minimal bridge to the native v9 decimal controller. No Python number fallback."""
from pathlib import Path
import ctypes as C
import subprocess
import sys
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'action_native'))
from probe import prepare, sha

JS = '9250511551c32d19f597a6f6f00dabbb566ec0cc1785b10ee0d29adc4678b153'
WEIGHTS = '0be0ce6d4cfa0cfb6242db5cc5ed469f65275ec991c52a401752f198b542548d'
PREFIX = b'HIADEC09'
INPUT, OUTPUT = 92240, 66
OP = ('add', 'sub', 'mul')
DIGITS = '0123456789'
BATCH = C.c_ubyte * OUTPUT


def original():
    base = ROOT.parent / 'arithmetic_cell'
    if sha((base / 'arithmetic.js').read_bytes()) != JS:
        raise ValueError("unexpected weight source")
    code = ("import {makeArithmetic} from './arithmetic.js';"
            "process.stdout.write(Buffer.from(makeArithmetic().weights().buffer));")
    data = subprocess.check_output(['node', '--input-type=module', '-e', code], cwd=base)
    return from_bytes(data, WEIGHTS)


def from_bytes(data, expected):
    if not isinstance(data, bytes) or sha(data) != expected or len(data) != 92160:
        raise ValueError("source weight identity")
    w = np.frombuffer(data, dtype='<f4').reshape(18, 10, 128)
    if not np.isfinite(w).all() or np.abs(w).max() >= 2048:
        raise ValueError("Q20 range")
    return w


def encode(w):
    """Quantize coefficients only. No decimal labels or gate convolution here."""
    if w.shape != (18, 10, 128) or w.dtype != np.dtype('<f4'):
        raise ValueError("shape")
    q = np.rint(w.astype(np.float64) * (1 << 20)) + (1 << 31)
    if not (np.isfinite(q).all() and q.min() >= 0 and q.max() < 2**32):
        raise ValueError("quantization range")
    return q.astype('<u4').tobytes() + bytes(4)


def header(op, x, y, carry=None):
    """Wire transformation only. Inputs are unsigned decimal strings."""
    if op not in OP or any(type(s) is not str or not 1 <= len(s) <= 32 or
                           any(c not in DIGITS for c in s) for s in (x, y)):
        raise ValueError("operands")
    kind = OP.index(op)
    if carry is not None:
        if type(carry) is not int or not 0 <= carry <= 9:
            raise ValueError("state")
        kind += 3
    rt = bytearray(PREFIX + bytes((kind, len(x), len(y), carry or 0)))
    for s in x, y:
        rt.extend(bytes(DIGITS.index(c) for c in reversed(s)).ljust(32, b'\x00'))
    return bytes(rt)


class Machine:
    def __init__(self, deps, tmp):
        if sys.byteorder != 'little':
            raise ValueError("little-endian native target required")
        _, native = prepare(deps)
        from hepta import hia_agent_assembly
        src = (ROOT / 'decimal.hepta').read_bytes()
        core = hia_agent_assembly.assemble_program(src.decode('ascii'))
        image = native.emit_program_machine(core, foreign_buffer_exports=tuple(
            (name, 1 << 20) for name in ('decimal', 'projection', 'revise', 'quantize')))
        left, right = tmp / 'one.so', tmp / 'two.so'
        for path in left, right:
            native.compile_program_machine(image, program=core, output=path, linker='ld')
        if left.read_bytes() != right.read_bytes():
            raise ValueError("nonreproducible native emission")
        self.identity = dict(source=sha(src), core=core.sha256, object=sha(image.object_bytes),
                             elf=sha(left.read_bytes()), object_bytes=len(image.object_bytes),
                             elf_bytes=left.stat().st_size)
        self.library = C.CDLL(str(left))
        self.invoke = self.library.decimal
        self.invoke.argtypes = [C.c_void_p, C.c_size_t, C.c_void_p, C.c_size_t]
        self.invoke.restype = C.c_uint32
        self.project, self.write = self.library.projection, self.library.revise
        self.quantize = self.library.quantize
        for fn in self.project, self.write, self.quantize:
            fn.restype = self.invoke.restype
            fn.argtypes = self.invoke.argtypes

    def raw(self, packet, capacity=OUTPUT):
        dst = (C.c_ubyte * capacity)()
        result = self.invoke(packet, len(packet), dst, capacity)
        return result, bytes(dst) if result == 0 else None

    def attach(self, w, expected):
        """The caller owns the release policy. This is only an equality check."""
        checked = from_bytes(w.tobytes(), expected)
        model = self.convert(checked.tobytes())
        if model is None:
            raise ValueError("native quantization")
        return Reader(self, model, expected)

    def convert(self, packet):
        dst = C.create_string_buffer(92160)
        if self.quantize(packet, len(packet), dst, len(dst)):
            return None
        return dst.raw + bytes(4)


class Reader:
    """One in-memory handle per calling thread. No shared mutable request state."""
    def __init__(self, machine, model, version):
        self.machine, self.version = machine, version
        self.quantized = sha(model)
        self._src = C.create_string_buffer(bytes(76) + model, INPUT)
        self._out = BATCH()

    def run(self, op, x, y, carry=None):
        wire = header(op, x, y, carry)
        C.memmove(self._src, wire, 76)
        status = self.machine.invoke(self._src, INPUT, self._out, OUTPUT)
        if status != 0:
            return None
        z = self._out
        if carry is not None:
            return DIGITS[z[0] >> 4] + DIGITS[z[0] & 15]
        if not 1 <= z[65] <= 64 or z[64] not in (0, 1):
            raise ValueError("invalid result wire")
        return ('-' if z[64] else '') + ''.join(DIGITS[d] for d in reversed(z[:z[65]]))

    def project_all(self):
        """Diagnostic scores in their integer wire form, including unassigned slots."""
        raw = (C.c_uint64 * 1)()
        values = np.empty((18, 10, 128), dtype=np.int64)
        for p in range(18):
            for x in range(10):
                C.memmove(self._src, PREFIX + bytes((p, x, 0, 0)), 12)
                for j in range(128):
                    self._src[10] = bytes([j])
                    if self.machine.project(self._src, INPUT, raw, 8):
                        raise RuntimeError("score refused")
                    values[p, x, j] = raw[0]
        return values

    def branch(self, expected, plane, x, slot, desired):
        """A proposal is not publication. Old handle remains immutable."""
        if expected != self.quantized:
            raise ValueError("stale")
        fields = plane, x, slot, desired
        if any(type(i) is not int or not 0 <= i <= 255 for i in fields):
            raise ValueError("coordinates")
        C.memmove(self._src, PREFIX + bytes(fields) + bytes(64), 76)
        out = C.create_string_buffer(INPUT)
        if self.machine.write(self._src, INPUT, out, INPUT) != 0:
            return None
        return Reader(self.machine, out.raw[76:], self.version)

    def snapshot(self):
        return self._src.raw[76:]
