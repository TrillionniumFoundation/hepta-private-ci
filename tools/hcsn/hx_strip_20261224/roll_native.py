"""On-demand CPU backend. The native VJP differentiates the incoming state and every frame."""

import ctypes as ct
from functools import lru_cache
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import torch
from torch.autograd.function import once_differentiable

from roll_cell import MODES, table, compact, equilibrium

COMPACT = {f"curve{n}": n for n in (64, 128, 256, 1024)}
BASIC = {"tanh": 2, "ssm": 3, "lif": 4}


@lru_cache(None)
def binary(grid=1024):
    if grid not in COMPACT.values():
        raise ValueError("unsupported grid")
    with tempfile.TemporaryDirectory() as temp:
        name = str(Path(temp) / "roll.so")
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                f"-DHCSN_GRID={grid}",
                "-O3",
                "-ffp-contract=off",
                "-fno-math-errno",
                "-shared",
                "-fPIC",
                str(Path(__file__).resolve().with_suffix(".cpp")),
                "-o",
                name,
            ],
            check=True,
        )
        lib = ct.CDLL(name)
        prefix = [ct.c_int] + [ct.c_long] * 3
        lib.roll_forward.argtypes = prefix + [ct.c_float] + [ct.c_void_p] * 5
        lib.roll_reverse.argtypes = prefix + [ct.c_void_p] * 5
        lib.roll_forward.restype = lib.roll_reverse.restype = None
        return lib


@lru_cache(None)
def parameters(mode):
    if mode in BASIC:
        return BASIC[mode], torch.empty(0), 0.0, 0.0
    if mode in COMPACT:
        n = COMPACT[mode]
        tab = compact(n, np.float32)
        l, m, r = tab[n // 2 : n // 2 + 3, :2].astype(np.float64)
        f, h = (l + 6 * m + r) / 8
        a = 1 / (1 + 2 * f)
        return 0, torch.from_numpy(tab[:, :2].copy()), float(a * f), float(a * h)
    if mode not in MODES:
        raise ValueError(mode)
    tab = table(mode)
    q, c = equilibrium(tab, mode != "noqueue")
    return int(mode == "noqueue"), torch.tensor(tab[:, :2].copy(), dtype=torch.float32), q, c


class _Kernel(torch.autograd.Function):
    @staticmethod
    def forward(ctx, drive, initial, mode, grad):
        op, ctrl, _, center = parameters(mode)
        grid = COMPACT.get(mode, 1024)
        if op < 2 and ctrl.shape != (grid + 3, 2):
            raise ValueError("wrong control size")
        lib = binary() if grid == 1024 else binary(grid)
        state = initial.contiguous().clone()
        path = torch.empty_like(drive, memory_format=torch.contiguous_format)
        tape = drive.new_empty(
            (drive.numel() * (5 if op < 2 else 1)) if grad and op in (0, 1, 4) else 0
        )
        d = drive.contiguous()
        lib.roll_forward(
            op,
            *d.shape,
            center,
            ctrl.data_ptr(),
            d.data_ptr(),
            state.data_ptr(),
            path.data_ptr(),
            tape.data_ptr() if tape.numel() else None,
        )
        ctx.save_for_backward(path, tape)
        ctx.op = op
        ctx.grid = grid
        return path, state

    @staticmethod
    @once_differentiable
    def backward(ctx, output, terminal):
        path, tape = ctx.saved_tensors
        if ctx.op in (0, 1, 4) and not tape.numel():
            raise RuntimeError("reverse requested without a derivative tape")
        ds = terminal.resolve_neg().contiguous().clone()
        read = output.resolve_neg().contiguous()
        grad = torch.empty_like(path)
        lib = binary() if ctx.grid == 1024 else binary(ctx.grid)
        lib.roll_reverse(
            ctx.op,
            *path.shape,
            path.data_ptr(),
            tape.data_ptr() if tape.numel() else None,
            read.data_ptr(),
            ds.data_ptr(),
            grad.data_ptr(),
        )
        return grad, ds, None, None


def native(drive, state=None, mode="roll"):
    if (
        drive.ndim != 3
        or min(drive.shape) < 1
        or drive.device.type != "cpu"
        or drive.dtype != torch.float32
        or drive.layout != torch.strided
    ):
        raise ValueError("expected CPU float32 [batch,time,width]")
    op, _, q, _ = parameters(mode)
    shape = (3, drive.shape[0], drive.shape[2])
    if state is None:
        zero = drive.new_zeros(shape[1:])
        state = torch.stack([zero, zero + q, zero + q])
    else:
        if (
            state.shape != shape
            or state.device != drive.device
            or state.dtype != drive.dtype
            or state.layout != torch.strided
            or not torch.isfinite(state).all()
        ):
            raise ValueError("bad incoming state")
        if op < 2 and (
            (state[0].abs() > 1).any() or (state[1:] < 0).any() or (state[1:] > 0.294).any()
        ):
            raise ValueError("inadmissible queue")
    need = torch.is_grad_enabled() and (drive.requires_grad or state.requires_grad)
    return _Kernel.apply(drive.resolve_neg(), state.resolve_neg(), mode, need)
