"""Single-threaded CPU adjoint for the fixed SHD specialization."""

from pathlib import Path
import ctypes
from functools import lru_cache
from tempfile import TemporaryDirectory
import subprocess
import torch
from quotes import boundary, Q0, DQ, B0, BPRIME
from renewal_speech import motion
from hit_label import table

FLAGS = [
    "-O3",
    "-std=c11",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-fPIC",
    "-shared",
    "-ffp-contract=off",
]


@lru_cache(maxsize=1)
def build():
    src = Path(__file__).resolve().with_name("renewal_system.c")
    with TemporaryDirectory() as td:
        name = Path(td) / "walk.so"
        subprocess.run(["cc", *FLAGS, str(src), "-lm", "-o", str(name)], check=True)
        so = ctypes.CDLL(str(name))
    run = so.run_walk
    run.argtypes = [ctypes.c_size_t, ctypes.c_int] + [ctypes.c_void_p] * 5
    run.restype = ctypes.c_int
    return run


def _invoke(params, result, saved, vector, adjoint):
    n, t, _ = params.shape
    for x in (params, result, saved, vector, adjoint):
        if x is None:
            continue
        width = 31 if x is saved else 2
        if (
            x.shape != (n, t, width)
            or x.device.type != "cpu"
            or x.dtype != torch.float64
            or not x.is_contiguous()
            or x.is_neg()
            or x.is_conj()
        ):
            raise ValueError("bad buffer")
    ptrs = [
        x.data_ptr() if x is not None else None
        for x in (params, result, saved, vector, adjoint)
    ]
    if build()(n, t, *ptrs):
        raise ArithmeticError("walk failed")


class Walk(torch.autograd.Function):
    @staticmethod
    def forward(ctx, theta, cache):
        if (
            theta.dtype != torch.float64
            or theta.device.type != "cpu"
            or theta.ndim != 4
            or theta.size(-1) != 2
        ):
            raise TypeError("expected CPU float64 batch,time,channel,2")
        n, t, w, _ = theta.shape
        if min(n, t, w) < 1 or t > 128 or not isinstance(cache, bool):
            raise ValueError("unsupported")
        if not bool(
            (theta[..., 0].abs() <= 1.1).all()
            & (theta[..., 1] >= 0.35).all()
            & (theta[..., 1] <= 0.8).all()
        ):
            raise ValueError("out of chamber")
        p = theta.transpose(1, 2).contiguous().reshape(n * w, t, 2)
        out = torch.empty_like(p)
        saved = (
            p.new_empty((n * w, t, 31)) if cache and ctx.needs_input_grad[0] else None
        )
        _invoke(p, out, saved, None, None)
        ctx.save_for_backward(p, saved)
        ctx.shape = theta.shape
        return out.reshape(n, w, t, 2).transpose(1, 2)

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, g):
        p, saved = ctx.saved_tensors
        v = g.transpose(1, 2).contiguous().reshape_as(p)
        out = torch.empty_like(p)
        _invoke(p, None, saved, v, out)
        n, t, w, _ = ctx.shape
        return out.reshape(n, w, t, 2).transpose(1, 2), None


def reprice(logs):
    code = (logs + 54) / 63
    if not bool(((code >= 0) & (code <= 1)).all()):
        raise ValueError("outside contract")
    price = boundary(Q0 + DQ * 0.95 * (2 * code - 1))
    return ((price - B0) / (DQ * BPRIME)).flatten(-2)


def native_feature(z, co, cache):
    m = motion(table(0.75 * z, co))
    return reprice(Walk.apply(m, cache))
