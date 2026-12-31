"""F64 host front end, HIA dispatch and exact packet-specific fallback."""
from pathlib import Path
from contextlib import contextmanager
import ctypes as ct
import sys
import subprocess
import time
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastkernel import ROOT, Kernel, np, ref, check, sha, workspace, emit, expand, budget
from lower import lower
from contract import rates

PTR = ct.c_void_p
SIZE = ct.c_size_t
CAP = {n: budget(28, n)["margin_integer"] for n in (64, 96, 128)}
OPTIONS = ["gcc", "-std=c11", "-O3", "-fPIC", "-shared", "-ffp-contract=off", "-fno-fast-math"]


def build(code, dest):
    subprocess.run([*OPTIONS, "-x", "c", "-", "-o", str(dest), "-lm"], input=code, check=True)
    return ct.CDLL(str(dest))


def coefficients(cells):
    table = []
    check(list(cells) == ["fast", "slow"])
    for token in (-1, 0, 1):
        values = []
        for cell in cells.values():
            check(not np.any(cell.core["input_projection.weight"][:, 1:]))
            values.append(rates(cell, token))
        table.append([np.r_[values[0][key][:2], values[1][key][:2]]
                     for key in ("db", "g", "rb", "da", "ra")])
    packed = np.array(table, dtype="<f8")
    check(packed.shape == (3, 5, 4) and np.isfinite(packed).all())
    return packed


def validate(x):
    check(type(x) is np.ndarray and x.ndim == 2 and x.dtype == np.dtype("i1")
          and x.flags.c_contiguous and 0 < len(x) <= 16384 and x.shape[1] in CAP)


class Host:
    def __init__(self, context, cells):
        self.table = coefficients(cells)
        dest = context[0] / "host.so"
        self.lib = build((ROOT / "host.c").read_bytes(), dest)
        self.receipt = dict(elf=sha(dest.read_bytes()), rates=sha(self.table.tobytes()))
        for name in ("project", "prepare_input", "double_control"):
            f = getattr(self.lib, name)
            f.argtypes = [PTR, SIZE, SIZE, PTR, PTR]
            f.restype = ct.c_int
        self.call = self.lib.dispatch
        self.call.argtypes = [PTR, PTR, SIZE, PTR, SIZE, PTR, SIZE]
        self.call.restype = ct.c_int

    def features(self, x):
        validate(x)
        h = np.empty((len(x), 24), "<f8")
        check(self.lib.project(x.ctypes.data, *x.shape, self.table.ctypes.data, h.ctypes.data) == 0)
        return h

    def pack(self, x, h):
        validate(x)
        check(h.shape == (len(x), 24) and h.dtype == np.dtype("<f8") and h.flags.c_contiguous)
        p = np.empty((len(x), x.shape[1]+6), "<u8")
        check(self.lib.prepare_input(x.ctypes.data, *x.shape, h.ctypes.data, p.ctypes.data) == 0)
        return p

    def dispatch(self, unit, p):
        check(p.dtype == np.dtype("<u8") and p.flags.c_contiguous and
              p.ndim == 2 and p.shape[1] in (70, 102, 134) and 0 < len(p) <= 16384)
        y = np.zeros((len(p), 52), "<u8")
        check(self.call(unit.entry, unit.data, len(unit.data), p.ctypes.data, 8*p.shape[1],
                        y.ctypes.data, len(p)) == 0, "dispatch")
        return y


class Alternate:
    def __init__(self, context, packet, unroll=8):
        self.data = expand(packet)
        path, asm, _ = context
        t = time.perf_counter_ns()
        source = emit(unroll)
        ir = asm.assemble_program(source)
        code = lower(ir).encode()
        middle = time.perf_counter_ns()
        dst = path / ("checked" + str(unroll) + ".so")
        self.lib = build(code, dst)
        self.entry = self.lib.checked
        self.entry.argtypes = [PTR, SIZE]*3
        self.entry.restype = ct.c_uint64
        self.setup_ns = dict(assemble_lower=middle-t, build_load=time.perf_counter_ns()-middle)
        self.receipt = dict(source=sha(source.encode()), ir=ir.sha256, c=sha(code),
                            elf=sha(dst.read_bytes()), elf_bytes=dst.stat().st_size)


class Model:
    def __init__(self, host, kernel, packet):
        check(kernel.data == expand(packet))
        self.host, self.kernel = host, kernel
        words = np.frombuffer(packet, "<u8")
        columns = np.full(60, -0.0)  # Preserve both signs of the original inactive zeros.
        columns[list(ref.S)] = np.ldexp(words[:8].astype(float), -29)*ref.SIGNS
        self.w = np.array([-columns/2, columns/2], "<f4")
        self.theta = words[8:].reshape(12, 2).astype(float)/100
        check(sha(self.w.tobytes()) == "30b50c6c27ce0d08457ae0fb30b8c909fc6f4170b03a5c8d4ce7fee150629ed5")

    def exact(self, x, h):
        # Reconstruct both masses without using any previously saved score vector.
        p, d = self.theta.T
        plus = minus = np.full((len(x), 12), 1/24)
        for row in x.T:
            pos = (row > 0)[:, None]
            up = ((1-d)*plus + d*minus)*np.where(pos, p, 1-p)
            down = ((1-d)*minus + d*plus)*np.where(pos, 1-p, p)
            mass = (up+down).sum(axis=1, keepdims=True)
            plus, minus = up/mass, down/mass
        a, z = plus+minus, plus-minus
        return ref.parts.prediction(np.column_stack([h, z, z/a, a*h[:, :1]]), self.w)

    def double_control(self, x, h):
        validate(x)
        mass = np.empty((len(x), 24), "<f8")
        check(self.host.lib.double_control(x.ctypes.data, *x.shape, self.theta.ctypes.data,
                                           mass.ctypes.data) == 0)
        a, z = mass[:, :12], mass[:, 12:]
        return ref.parts.prediction(np.column_stack([h, z, z/a, a*h[:, :1]]), self.w)

    def gate(self, raw, x, h):
        pair = raw[:, 48:50].view("<i8")
        signed = pair[:, 0]-pair[:, 1]
        route = abs(signed) <= CAP[x.shape[1]]
        fixed = np.ldexp(signed.astype(float), -57)
        score = fixed.copy()
        if route.any():
            score[route] = self.exact(x[route], h[route])
        return dict(score=score, fixed=fixed, positive=score > 0, redirect=route)

    def __call__(self, symbols):
        check(type(symbols) is np.ndarray and symbols.ndim == 2 and 0 < len(symbols) <= 16384
              and symbols.shape[1] in CAP and symbols.dtype == np.dtype("i1"))
        x = symbols.copy(order="C")
        h = self.host.features(x)
        y = self.host.dispatch(self.kernel, self.host.pack(x, h))
        return self.gate(y, x, h)


@contextmanager
def reader(packet, backend="hia"):
    """Receive Joined.q28. The default uses the stock HIA native object."""
    check(backend in ("hia", "checked"))
    expand(packet)
    with workspace() as context:
        kernel = (Kernel if backend == "hia" else Alternate)(context, packet, 8)
        m = Model(Host(context, ref.load()), kernel, packet)
        active = True

        def run(symbols):
            check(active, "closed")
            return m(symbols)
        try:
            yield run
        finally:
            active = False
