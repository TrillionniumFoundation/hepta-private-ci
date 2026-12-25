"""Fused nominal increments from a fresh pool for at most eight frames, CPU VJP."""

from functools import lru_cache
from pathlib import Path
import ctypes as ct
import math
import subprocess
import tempfile
import torch
from torch.autograd.function import once_differentiable
from nominal_flow import Flow, grid, UNIT, RATES, TICKS
from nominal import Nominal


@lru_cache(1)
def binary():
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "nominal.so"
        src = Path(__file__).resolve().with_suffix(".cpp")
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                "-fno-math-errno",
                "-Wall",
                "-Wextra",
                "-shared",
                "-fPIC",
                str(src),
                "-o",
                str(out),
            ],
            check=True,
        )
        lib = ct.CDLL(str(out))
    common = [ct.c_int64, ct.c_int, ct.c_int64, ct.c_double, ct.c_double]
    lib.face_forward.argtypes = common + [ct.c_double] + [ct.c_void_p] * 4
    lib.face_forward.restype = ct.c_int
    lib.face_reverse.argtypes = common + [ct.c_void_p] * 3
    lib.face_reverse.restype = None
    return lib


@lru_cache(2)
def _constants(growth):
    s, c, p = Nominal(growth).moments(0.1, 0.2)
    bank = torch.from_numpy(grid(growth)).double() / UNIT
    a, b, d = bank.unbind(-1)
    return torch.stack((a, 8 * b + 6 * (d - a)), dim=-1).contiguous(), float(8 * c + 6 * (p - s))


class _Section(torch.autograd.Function):
    @staticmethod
    def forward(ctx, d, growth, retain, track):
        n, t, m = d.shape
        tab, center = _constants(growth)
        if (
            tab.shape != (925, 205, 2)
            or d.dtype != torch.double
            or not d.is_contiguous()
            or d.is_cuda
        ):
            raise ValueError("CPU layout")
        out = torch.empty_like(d)
        tape = d.new_empty(n, m, 3 * t * (t + 2)) if track else None
        args = n, t, m, growth, retain
        code = binary().face_forward(
            *args,
            center,
            tab.data_ptr(),
            d.data_ptr(),
            out.data_ptr(),
            tape.data_ptr() if track else None
        )
        if code:
            raise ValueError("invalid drive or section shape")
        if track:
            ctx.save_for_backward(tape)
            ctx.args = args
        return out

    @staticmethod
    @once_differentiable
    def backward(ctx, delta):
        (tape,) = ctx.saved_tensors
        grad = delta.contiguous()
        result = torch.empty_like(grad)
        binary().face_reverse(*ctx.args, tape.data_ptr(), grad.data_ptr(), result.data_ptr())
        return result, None, None, None


def increments(d, growth, retain):
    if (
        d.ndim != 3
        or not 1 <= d.shape[1] <= TICKS
        or d.numel() == 0
        or d.device.type != "cpu"
        or d.dtype not in (torch.float, torch.double)
        or growth not in RATES
        or not math.isfinite(retain)
        or not 0 <= retain <= 1
    ):
        raise ValueError("CPU, shape (batch,1..8,width), float32/64, valid rates required")
    track = torch.is_grad_enabled() and d.requires_grad
    return _Section.apply(d.double().contiguous(), float(growth), float(retain), track)


@lru_cache(64)
def response(growth, retain, n=8):
    """Offsets and triangular tangent of the nominal pressure at zero drive."""
    z = torch.zeros(n, dtype=torch.double)

    def f(d):
        m = increments(d.view(1, n, 1), growth, retain).view(n)
        return 2 * (m / (0.1 * growth) - 1)

    with torch.enable_grad():
        center = f(z)
        jac = torch.autograd.functional.jacobian(f, z)
    if not (torch.all(jac.diag() > 0) and jac.triu(1).abs().max() == 0):
        raise ValueError("degenerate response")
    direct = torch.diag(jac.diag().reciprocal())
    full = torch.linalg.solve_triangular(jac, torch.eye(n, dtype=torch.double), upper=False)
    return center, direct, full


def calibrated(d, growth, retain, compensate):
    center, diag, inv = response(growth, retain, d.shape[1])
    m = increments(d, growth, retain)
    y = 2 * (m / (0.1 * growth) - 1) - center[:, None]
    return ((inv if compensate else diag) @ y).to(d.dtype)
