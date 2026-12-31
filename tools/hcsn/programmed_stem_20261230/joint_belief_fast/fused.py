"""One dispatch per batch with bounded per-row scratch and exact cold packet verification."""
from pathlib import Path
from contextlib import contextmanager
import ctypes as ct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastreader import Host, Alternate, Model, SIZE, PTR, CAP, build
from fastkernel import ROOT, workspace, expand, check, sha, ref, np
from machines import Planned


class Pipeline:
    def __init__(self, ctx):
        code = (ROOT/"host.c").read_bytes() + b"\n" + (ROOT/"pipeline.c").read_bytes()
        dest = ctx[0]/"pipeline.so"
        self.lib = build(code, dest)
        self.fn = self.lib.pipeline
        self.fn.argtypes = [PTR, PTR, PTR, SIZE, SIZE, PTR, ct.c_int64, PTR, PTR]
        self.fn.restype = ct.c_int
        self.receipt = dict(code=sha(code), elf=sha(dest.read_bytes()))


class Fused:
    def __init__(self, model, pipeline):
        self.model, self.pipeline = model, pipeline

    def __call__(self, symbols):
        check(type(symbols) is np.ndarray and symbols.ndim == 2 and 0 < len(symbols) <= 16384
              and symbols.shape[1] in CAP and symbols.dtype == np.dtype("i1"))
        x = symbols.copy(order="C")
        n = len(x)
        fixed = np.empty(n, "<f8")
        route = np.empty(n, bool)
        unit, host = self.model.kernel, self.model.host
        rc = self.pipeline.fn(unit.entry, unit.data, x.ctypes.data, *x.shape, host.table.ctypes.data,
                              CAP[x.shape[1]], fixed.ctypes.data, route.ctypes.data)
        check(rc in (0, 1), "invalid observation or native error")
        score = fixed.copy()
        if rc:
            redirected = x[route]
            score[route] = self.model.exact(redirected, host.features(redirected))
        return dict(score=score, fixed=fixed, redirect=route, positive=score > 0)


@contextmanager
def reader(packet, *, backend="scheduled"):
    """Default to the checked, register-scheduled HIA object. Single writer."""
    check(backend in ("scheduled", "bounded", "translated"))
    expand(packet)
    with workspace() as ctx:
        kernel = (Alternate(ctx, packet) if backend == "translated" else
                  Planned(ctx, packet, bounded=backend == "bounded"))
        model = Model(Host(ctx, ref.load()), kernel, packet)
        run = Fused(model, Pipeline(ctx))
        valid = True

        def infer(symbols):
            check(valid, "closed")
            return run(symbols)
        try:
            yield infer
        finally:
            valid = False
