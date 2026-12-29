"""HIA v9 read, edit, erase and transition decode for the bounded Walsh memory."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path

import numpy as np

from tools.hcsn.binding_stem_20261228.circuit import N


class WalshCore:
    """Only use with a fresh build directory. The caller controls its lifetime."""
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("walsh.hepta").read_bytes()
        program = assemble_program(source)
        path = Path(directory) / "walsh.so"
        exports = (("walsh_get", 8192), ("walsh_put", 8192), ("walsh_decode", 8192))
        build = build_core(program, path, backend="native", kind="shared",
                           foreign_buffer_exports=exports)
        if not build["ok"] or sha256(path.read_bytes()).hexdigest() != build["artifact_sha256"]:
            raise RuntimeError("Walsh core build failed")
        self.report = {k: build[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(path.resolve()))
        buf = (ct.c_void_p, ct.c_uint64)
        self.lib.walsh_decode.argtypes = buf * 2
        self.lib.walsh_get.argtypes = buf + (ct.c_uint64,)
        self.lib.walsh_put.argtypes = buf * 2 + (ct.c_uint64,) * 3
        for name, _ in exports:
            getattr(self.lib, name).restype = ct.c_uint64

    def decode(self, scores):
        values = np.asarray(scores)
        if (values.shape != (272, 4) or values.dtype != np.dtype("<f4")
                or not np.isfinite(values).all()):
            raise ValueError("expected finite little-endian binary32 scores")
        data = np.ascontiguousarray(values)
        out = np.full((N + 1, N), N + 1, dtype="<u8")
        status = self.lib.walsh_decode(data.ctypes.data, data.nbytes,
                                       out.ctypes.data, out.nbytes)
        if status or out.max() > N:
            raise ArithmeticError("HIA transition decode")
        return out


def _index(key):
    if (isinstance(key, (bool, np.bool_)) or not isinstance(key, (int, np.integer))
            or not 0 <= key < N):
        raise ValueError("invalid four-bit index")
    return int(key)


class NativeMemory:
    """Owned integer field A = sqrt(d) F.T. One thread and one arity per field."""
    def __init__(self, transition, core):
        values = np.asarray(transition)
        if (values.shape != (N + 1, N) or values.dtype.kind not in "iu"
                or values.min() < 0 or values.max() > N):
            raise ValueError("invalid transition")
        self._table = np.full((N + 1, N + 1), N, dtype="<u8")
        self._table[:, :N] = values
        self._table.flags.writeable = False
        self._lib = core.lib
        self._fields = {}
        self.count = self.refused = self.changed = 0

    @property
    def fields(self):
        # For inspection and the story interpreter's active parameter counter.
        return {name: a.copy() for name, a in self._fields.items()}

    def _binding(self, name, args):
        if len(args) == 1:
            dim, key = N, _index(args[0])
        elif len(args) == 2:
            dim, key = N*N, N*_index(args[0]) + _index(args[1])
        else:
            raise ValueError("invalid key arity")
        a = self._fields.get(name)
        if a is None:
            a = self._fields[name] = np.zeros((dim, 4), dtype="<i8")
        if a.shape != (dim, 4):
            raise ValueError("field arity changed")
        return a, key

    def _read(self, a, key):
        result = self._lib.walsh_get(a.ctypes.data, a.nbytes, key)
        if result > N:
            raise ArithmeticError("non-bipolar field or HIA read error")
        return result

    def get(self, name, *args):
        a, key = self._binding(name, args)
        result = self._read(a, key)
        return None if result == N else result

    def put(self, name, value, *args):
        requested = N if value is None else _index(value)
        a, key = self._binding(name, args)
        old = self._read(a, key)
        t = self._table
        chosen = self._lib.walsh_put(a.ctypes.data, a.nbytes, t.ctypes.data,
                                     t.nbytes, key, old, requested)
        if chosen > N:
            raise ArithmeticError("HIA write error")
        refused = requested != N and chosen == N
        expected = old if refused else chosen
        if self._read(a, key) != expected:
            raise ArithmeticError("HIA field self-read failed")
        self.count += 1
        self.refused += int(refused)
        self.changed += int(old != expected)
