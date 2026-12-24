"""Exact uint8 sufficient statistics via a native two-lane HIA primitive on x86-64."""

import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import torch

from moment_editor import Moments

HERE = Path(__file__).resolve().parent
OBJECT = "405f54e027cf0b9a261899453ffd7caba05f16807399fc3aea996ba6cc31fb4a"
CAP = 65535 * 255**2
REJECT = 2**32 - 1


def build(path=None):
    with tempfile.TemporaryDirectory() as tmp:
        obj = Path(tmp) / "moment_pair.o" if path is None else Path(path).resolve()
        so = Path(tmp) / "moment.so"
        if path is None:
            cli = [
                sys.executable,
                "-c",
                "from hepta.cli import hia_main;raise SystemExit(hia_main())",
            ]
            subprocess.run(
                cli + ["build", str(HERE / "moment_pair.hepta"), "-o", str(obj)],
                check=True,
                stdout=subprocess.DEVNULL,
            )
        if sha256(obj.read_bytes()).hexdigest() != OBJECT:
            raise ValueError("use the pinned x86-64 Hepta backend")
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fPIC",
                "-shared",
                "-O3",
                str(obj),
                str(HERE / "moment_bridge.c"),
                "-o",
                str(so),
            ],
            check=True,
        )
        lib = ct.CDLL(str(so))
        lib.moment_pair.argtypes = [ct.c_uint64] * 3
        lib.moment_pair.restype = ct.c_uint64
        lib.make_record.argtypes = [ct.c_void_p, ct.c_size_t, ct.c_size_t, ct.c_void_p, ct.c_size_t]
        lib.make_record.restype = ct.c_int
        lib.combine.argtypes = [ct.c_void_p] * 3 + [ct.c_size_t]
        lib.combine.restype = ct.c_int
        return lib


def shape(width):
    if not 1 <= width <= 513:
        raise ValueError("invalid augmented width")
    return width * (width + 1) // 2 + 10 * width


def dimension(record, d):
    if record.shape != (shape(d),) or record.dtype != np.uint32 or not record.flags.c_contiguous:
        raise ValueError("bad integer record")
    n, t = divmod(int(record[-11]), 255**2)
    if t or not 1 <= n <= 65535 or int(record.max()) > n * 255**2:
        raise ValueError("invalid count or value")
    if sum(map(int, record[-10:])) != n * 255**2:
        raise ValueError("inconsistent label count")
    return n


def encode(lib, x, y):
    if x.ndim != 3 or x.shape[1] != 8 or not 1 <= x.shape[-1] <= 64 or not 1 <= len(x) <= 65535:
        raise ValueError("expected 1..65535 eight-frame inputs with 1..64 features")
    if (
        x.device.type != "cpu"
        or y.device.type != "cpu"
        or x.dtype != torch.uint8
        or y.dtype != torch.long
    ):
        raise TypeError("expected byte features and int64 class indices on CPU")
    if y.shape != (len(x),) or int(y.min()) < 0 or int(y.max()) > 9:
        raise ValueError("bad class indices")
    d = x.size(1) * x.size(2) + 1
    data = np.zeros((len(x), d + 10), dtype=np.uint8)
    data[:, : d - 1] = x.flatten(1).numpy()
    data[:, d - 1] = 255
    data[np.arange(len(x)), d + y.numpy()] = 255
    out = np.zeros(shape(d), dtype=np.uint32)
    if lib.make_record(data.ctypes.data, len(x), d, out.ctypes.data, len(out)):
        raise ArithmeticError("native accumulation rejected")
    if dimension(out, d) != len(x):
        raise ArithmeticError("record length")
    return out


def merge(lib, a, b, d=513):
    n = dimension(a, d) + dimension(b, d)
    if n > 65535:
        raise OverflowError("split into separate records")
    out = np.empty_like(a)
    if lib.combine(a.ctypes.data, b.ctypes.data, out.ctypes.data, len(out)):
        raise ArithmeticError("native merge rejected")
    if dimension(out, d) != n:
        raise ArithmeticError("merge count")
    return out


def restore(buf, d=513):
    dimension(buf, d)
    G = np.zeros((d, d), dtype=np.float64)
    H = np.empty((d, 10), dtype=np.float64)
    i = 0
    for j in range(d):
        stop = i + d - j
        G[j, j:] = buf[i:stop]
        G[j:, j] = G[j, j:]
        H[j] = buf[stop : stop + 10]
        i = stop + 10
    return Moments(torch.from_numpy(G / 65025), torch.from_numpy(H / 65025))


def verify(lib):
    rng = np.random.default_rng(131)
    call = lib.moment_pair
    pair = lambda a, b: int(a) + (int(b) << 32)
    samples = 0
    for high in (False, True):
        for u in (0, 1, 255, CAP - 255, CAP, CAP + 1, REJECT):
            for v in (0, 1, 255, CAP, CAP + 1, REJECT):
                for m in (0, 1, 255, 256, 2**64 - 1):
                    a, b = (pair(1, u), pair(1, v)) if high else (pair(u, 1), pair(v, 1))
                    value = u + m * v
                    wanted = (
                        REJECT
                        if m > 255 or value > CAP or v > CAP
                        else (pair(1 + m, value) if high else pair(value, 1 + m))
                    )
                    assert call(a, b, m) == wanted
                    samples += 1
    for l, h, u, v, m in rng.integers(0, 256, (30000, 5)):
        a = int(l) * 16000000
        b = int(h) * 16000000
        assert call(pair(a, b), pair(u, v), int(m)) == pair(a + m * u, b + m * v)
        samples += 1
    # An exact float64 matrix multiplication is an independent oracle for integer totals < 2^32.
    summaries = []
    for n, d in ((83, 64), (531, 8), (65535, 1)):
        z = rng.integers(0, 256, (n, 8, d), dtype="u1")
        if n == 65535:
            z.fill(255)
        x = torch.from_numpy(z)
        y = torch.arange(n) % 10
        k = d * 8 + 1
        parts = [
            encode(lib, u, v) for u, v in zip(x.tensor_split(3), y.tensor_split(3), strict=True)
        ]
        whole = encode(lib, x, y)
        ab = merge(lib, parts[0], parts[1], k)
        cb = merge(lib, parts[2], parts[1], k)
        assert np.array_equal(whole, merge(lib, ab, parts[2], k))
        assert np.array_equal(whole, merge(lib, cb, parts[0], k))
        G, H = restore(whole, k)
        Z = np.column_stack([z.reshape(n, -1).astype(float), np.full(n, 255, dtype=float)])
        Y = np.eye(10)[y.numpy()] * 255
        assert np.array_equal(G.numpy(), (Z.T @ Z) / 65025)
        assert np.array_equal(H.numpy(), (Z.T @ Y) / 65025)
        if n == 65535:
            assert int(whole.max()) == CAP
            try:
                merge(lib, whole, parts[0], k)
            except OverflowError:
                pass
            else:
                raise AssertionError("overflow")
        summaries.append(
            dict(n=n, width=d, payload=whole.nbytes, hash=sha256(whole.tobytes()).hexdigest())
        )
    return dict(object=OBJECT, cases=samples, summaries=summaries)


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(json.dumps(verify(build()), indent=2))
