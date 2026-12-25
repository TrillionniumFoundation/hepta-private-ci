"""Streaming CPU kernel for the log or bounded boundary. Explicit, first-order-only VJP."""

from functools import lru_cache
import ctypes as ct
from pathlib import Path
import json
import subprocess
import tempfile
import torch
from torch.autograd.function import once_differentiable
import restart_log as theory

OPS = {"z": 0, "q": 1, "tanh": 2, "read": 3}


@lru_cache(None)
def binary():
    with tempfile.TemporaryDirectory() as path:
        libpath = Path(path) / "restart.so"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                "-fno-math-errno",
                "-fPIC",
                "-shared",
                "-Wall",
                "-Wextra",
                "-Werror",
                str(Path(__file__).with_suffix(".cpp")),
                "-o",
                str(libpath),
            ],
            check=True,
        )
        lib = ct.CDLL(str(libpath))
    lib.boundary_forward.argtypes = [ct.c_int64] * 3 + [ct.c_int] * 2 + [ct.c_void_p] * 7
    lib.boundary_forward.restype = ct.c_int
    lib.boundary_reverse.argtypes = [ct.c_int64] * 3 + [ct.c_void_p] * 6
    lib.boundary_reverse.restype = ct.c_int
    return lib


@lru_cache(None)
def constants():
    doc = json.loads(Path(__file__).with_name("restart_table.json").read_text())
    tab = torch.tensor(doc["table"], dtype=torch.double) / (1 << 32)
    values = torch.tensor(theory.constants(), dtype=torch.double)
    if (
        tab.shape != (97, 4)
        or values.shape != (7,)
        or doc["unit"] != 1 << 32
        or not torch.isfinite(tab).all()
    ):
        raise ValueError("incompatible restart table")
    return values, tab


class _Run(torch.autograd.Function):
    @staticmethod
    def forward(ctx, drive, state, rates, op, simple, grad):
        d = drive.contiguous()
        s = state.contiguous().clone()
        p = rates.contiguous()
        c, t = constants()
        out = torch.empty_like(d)
        tape = d.new_empty(d.shape + (6,)) if grad else None
        status = binary().boundary_forward(
            *d.shape,
            op,
            int(simple),
            c.data_ptr(),
            t.data_ptr(),
            p.data_ptr(),
            d.data_ptr(),
            s.data_ptr(),
            out.data_ptr(),
            tape.data_ptr() if grad else None,
        )
        if status:
            raise ValueError(f"restart recurrence domain or layout ({status})")
        if grad:
            ctx.save_for_backward(tape, p)
        return out, s

    @staticmethod
    @once_differentiable
    def backward(ctx, dy, ds):
        tape, p = ctx.saved_tensors
        gy = dy.contiguous()
        state = ds.contiguous().clone()
        grad = torch.empty_like(gy)
        dp = torch.empty_like(p)
        status = binary().boundary_reverse(
            *gy.shape,
            p.data_ptr(),
            tape.data_ptr(),
            gy.data_ptr(),
            state.data_ptr(),
            grad.data_ptr(),
            dp.data_ptr(),
        )
        if status:
            raise RuntimeError("restart VJP layout")
        return grad, state, dp, None, None, None


def run(x, code="q", state=None, rates=None, simple=False):
    if (
        x.ndim != 3
        or x.numel() == 0
        or x.device.type != "cpu"
        or x.dtype not in (torch.float32, torch.double)
    ):
        raise ValueError("require nonempty B,T,D floating input on CPU")
    if code not in OPS or (code == "tanh" and not simple):
        raise ValueError("unsupported price mode")
    n, _, d = x.shape
    x0 = x.double()
    if state is None:
        state = x0.new_zeros((2, n, d))
    if rates is None:
        rates = x0.new_tensor([0.24, 0.25, 0.875])
    for a, shape in [(state, (2, n, d)), (rates, (3,))]:
        if a.shape != shape or a.device.type != "cpu" or a.dtype != torch.double:
            raise ValueError("shape or precision for state or gains")
    grad = torch.is_grad_enabled() and (
        x0.requires_grad or state.requires_grad or rates.requires_grad
    )
    if code == "read" and grad:
        raise ValueError("this inverse is used only when writing weights")
    out, s = _Run.apply(x0, state, rates, OPS[code], simple, grad)
    return out.to(x.dtype), s


def logflow(x, mode="q", rates=None, simple=False):
    return run(x, mode, rates=rates, simple=simple)[0]
