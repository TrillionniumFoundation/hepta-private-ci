"""Bounded fixed-point causal compensation. The HIA object implements the entire scalar recurrence."""

import ctypes as ct
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from time import perf_counter as clock

import numpy as np
import torch

from roll_cell import table, N, RATE

HERE = Path(__file__).resolve().parent
OBJECT = "409b4b27422a680847c8b8ffa60d75f359d84f89d599988e4c897f9dbc50768c"
LIMITS = [2**27] * 4 + [2**31] * 2
OFFSETS = [v // 2 for v in LIMITS]
WEIGHTS = [14336244828, -4889065332, 255329084, -252258976, -422751210, -422751210]
ADD = 73739316668399616
BAD = 2**32 - 1
LEVELS = (8, 12, 16, 20, 27)


def proof():
    ctrl = table()

    def pair(j):
        k = N // 2 + 1
        a, b, c = map(Q, ctrl[k - 1 : k + 2, j].tolist())
        return (a + 6 * b + c) / 8, (c - a) * RATE / 2

    f, fx = pair(0)
    h, hx = pair(1)
    g = f - h * fx / hx
    k = -Q(65, 100) * hx / (1 + 2 * f)
    rho, motor, gain = Q(35, 100), Q(85, 1000), Q(15, 1000)
    den = [1, f - rho - gain * k, f * (1 - rho) - gain * k * g, -rho * f - gain * k * g]
    exact = [c / (motor * k) for c in den] + [-g, -g]
    assert [round(x * 2**31) for x in exact] == WEIGHTS
    total = sum(abs(v) * m for v, m in zip(WEIGHTS, OFFSETS))
    assert ADD == (2**30 << 31) - total + (1 << 30) and ADD > 0
    maximum = ADD + 2 * total
    assert maximum < 2**62 and (maximum >> 31) < 2**31
    error = sum(abs(a - Q(b, 2**31)) * Q(m, 2**27) for a, b, m in zip(exact, WEIGHTS, OFFSETS))
    assert 2 * g < 1
    bounds = []
    for bits in LEVELS:
        bound = (sum(map(abs, exact[:4])) * Q(1, 2 ** (bits + 1)) + error + Q(1, 2**28)) / (
            1 - 2 * g
        )
        bounds.append(float(bound))
    assert bounds[-1] < 6.4e-8
    return dict(integer_max=maximum, lower=ADD >> 31, upper=maximum >> 31, bounds=bounds)


def oracle(*codes):
    if len(codes) != 6 or any(not 0 <= v <= upper for v, upper in zip(codes, LIMITS)):
        return BAD
    return (1 << 30) + (
        (sum(w * (int(v) - m) for v, m, w in zip(codes, OFFSETS, WEIGHTS)) + (1 << 30)) >> 31
    )


def build(obj):
    if sha256(obj.read_bytes()).hexdigest() != OBJECT:
        raise ValueError("expected rest_filter from the pinned HIA build")
    with TemporaryDirectory() as tmp:
        so = Path(tmp) / "filter.so"
        run(
            [
                "cc",
                "-std=c11",
                "-O3",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fPIC",
                "-shared",
                str(obj),
                str(HERE / "rest_filter.c"),
                "-o",
                str(so),
            ],
            check=True,
        )
        lib = ct.CDLL(str(so))
    lib.rest_filter.argtypes = [ct.c_uint64] * 6
    lib.rest_filter.restype = ct.c_uint64
    src = np.ctypeslib.ndpointer(dtype=np.uint32, ndim=2, flags="C_CONTIGUOUS,ALIGNED")
    dst = np.ctypeslib.ndpointer(dtype=np.uint32, ndim=2, flags="C_CONTIGUOUS,ALIGNED,WRITEABLE")
    lib.filter_blocks.argtypes = [src, dst, ct.c_size_t, ct.c_size_t, ct.c_int]
    lib.filter_blocks.restype = ct.c_int
    return lib


def quantize(boundary, bits):
    if (
        bits not in LEVELS
        or boundary.ndim != 3
        or not torch.isfinite(boundary).all()
        or boundary.abs().max() > 0.5
    ):
        raise ValueError("invalid boundary for the linearized filter")
    u = boundary.transpose(1, 2).contiguous().double().numpy()
    return (np.rint(u.reshape(-1, u.shape[-1]) * 2**bits) * 2 ** (27 - bits) + 2**26).astype(
        np.uint32
    )


def native(lib, a, hia=True):
    b = np.empty_like(a)
    if lib.filter_blocks(a, b, *a.shape, int(hia)):
        raise ArithmeticError("filter rejected input")
    return b


def restore(codes, shape):
    n, t, d = shape
    return torch.from_numpy((codes.astype(float) - 2**30) / 2**27).view(n, d, t).transpose(1, 2)


def benchmark(lib, x):
    times = []
    for i in range(7):
        row = [0.0, 0.0]
        for use in (i % 2, 1 - i % 2):
            start = clock()
            data = native(lib, x, use)
            row[use] = clock() - start
            if use:
                expected = data
            else:
                ref = data
        assert np.array_equal(expected, ref)
        times.append(row)
    return times, sha256(expected.tobytes()).hexdigest()
