"""Exact HIA statistics for a common grid, disjoint complete groups and frozen features."""

from dataclasses import dataclass
from hashlib import sha256
import ctypes as ct
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import torch

from hia_moments import OBJECT

HERE = Path(__file__).resolve().parent
LIMIT = 1820
CAP = 65535 * 255**2


BLOCK = "8c5330f75765280d1a625a7ad250ab9ced022c763b199c8228f01f4f6576de5c"


def build(file, *, block=False):
    if sha256(file.read_bytes()).hexdigest() != (BLOCK if block else OBJECT):
        raise ValueError("use the pinned HIA object")
    with tempfile.TemporaryDirectory() as temp:
        so = Path(temp) / "group.so"
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-O3",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fPIC",
                "-shared",
                *(["-DHX_BLOCK"] if block else []),
                str(file),
                str(HERE / "group_pair.c"),
                "-o",
                str(so),
            ],
            check=True,
        )
        lib = ct.CDLL(str(so))
    size = ct.c_size_t
    u8 = np.ctypeslib.ndpointer(dtype=np.uint8, ndim=3, flags="C_CONTIGUOUS,ALIGNED")
    u32 = np.ctypeslib.ndpointer(dtype=np.uint32, ndim=1, flags="C_CONTIGUOUS,ALIGNED,WRITEABLE")
    lib.hx_groups.argtypes = [u8, size, size, size, size, u32, size, ct.c_int]
    lib.hx_groups.restype = ct.c_int
    return lib


def length(a, b):
    d = a + b
    return d + d * (d + 1) // 2 + a * b


def check(z, a):
    if not isinstance(z, np.ndarray) or z.dtype != np.uint8 or z.ndim != 3 or z.shape[1] != 6:
        raise ValueError("expected unsigned complete groups")
    b = z.shape[2] - a
    if not 0 < len(z) <= LIMIT or not 1 <= a <= 72 or not 1 <= b <= 72 or not z.flags.c_contiguous:
        raise ValueError("invalid layout or unsafe batch")
    return b


def raw(lib, z, a, native=True):
    b = check(z, a)
    r = np.empty(length(a, b), dtype=np.uint32)
    if lib.hx_groups(z, z.nbytes, len(z), a, b, r, len(r), int(native)):
        raise ArithmeticError("group accumulator rejected data")
    return r


def reference(z, a):
    check(z, a)
    # Integer products and partial sums here are exactly representable in binary64.
    X = z.reshape(-1, z.shape[-1]).astype(float)
    s = z.sum(1, dtype=float)
    A = X.T @ X
    q = np.r_[X.sum(0), A[np.triu_indices(len(A))], (s[:, :a].T @ s[:, a:]).ravel()]
    assert q.min() >= 0 and q.max() <= CAP
    return q.astype(np.uint32)


def prepare(x, y):
    if (
        x.ndim != 3
        or y.ndim != 3
        or x.shape[:2] != y.shape[:2]
        or x.size(1) != 8
        or len(x) % 6
        or len(x) == 0
    ):
        raise ValueError("whole aligned six-clip groups of eight frames are required")
    v = torch.cat([x, y], 2).double()
    if not v.isfinite().all():
        raise ValueError("nonfinite input")
    scale = torch.exp2(torch.ceil(torch.log2(v.abs().amax((0, 1)) / 127)).clamp_min(-30))
    q = torch.round(v / scale)
    if (q.abs() > 127).any() or not scale.isfinite().all():
        raise ValueError("grid outside representable range")
    data = (
        (q + 128)
        .to(torch.uint8)
        .unflatten(0, (-1, 6))
        .transpose(1, 2)
        .reshape(-1, 6, v.size(2))
        .contiguous()
    )
    return data.numpy(), tuple(scale.tolist())


def restore(z, grid):
    v = (torch.from_numpy(z).double() - 128) * torch.tensor(grid, dtype=torch.double)
    return v.unflatten(0, (-1, 8)).transpose(1, 2).flatten(0, 1)


def identity(a, grid, keys):
    # Caller supplies stable integer IDs for the original actor/script combinations.
    b = len(grid) - a
    if not (1 <= a <= 72 and 1 <= b <= 72 and keys and 8 * len(keys) <= LIMIT):
        raise ValueError("bad grid or group count")
    if any(type(j) is not int or j < 0 for j in keys) or not all(0 < s < np.inf for s in grid):
        raise ValueError("invalid group or scale")
    return b


@dataclass(frozen=True)
class Record:
    a: int
    grid: tuple
    keys: frozenset
    words: np.ndarray

    def __post_init__(self):
        b = identity(self.a, self.grid, self.keys)
        n = 8 * len(self.keys)
        d = self.a + b
        end = d + d * (d + 1) // 2
        if self.words.dtype != np.uint32 or self.words.shape != (length(self.a, b),):
            raise ValueError("record layout")
        if (
            self.words[:d].max() > n * 1530
            or self.words[d:end].max() > n * 6 * 255**2
            or self.words[end:].max() > n * 1530**2
        ):
            raise OverflowError("invalid count or moment bound")
        self.words.setflags(write=False)

    @classmethod
    def make(cls, lib, z, a, grid, ids):
        keys = frozenset(ids)
        if len(grid) != z.shape[-1] or len(z) != 8 * len(keys):
            raise ValueError("incomplete or repeated groups")
        return cls(a, grid, keys, raw(lib, z, a))

    def merge(self, other):
        if self.a != other.a or self.grid != other.grid or self.keys & other.keys:
            raise ValueError("different grid or duplicate groups")
        ids = self.keys | other.keys
        identity(self.a, self.grid, ids)
        values = self.words.astype(np.uint64) + other.words
        if values.max() > CAP:
            raise OverflowError("too many records")
        return Record(self.a, self.grid, ids, values.astype(np.uint32))

    def remove(self, other):
        # Only subtract a retained, previously included record from the same feature version.
        if self.a != other.a or self.grid != other.grid or not other.keys < self.keys:
            raise ValueError("not a strict subset with matching grid")
        if np.any(self.words < other.words):
            raise ValueError("moment underflow")
        return Record(self.a, self.grid, self.keys - other.keys, self.words - other.words)

    def digest(self):
        return sha256(self.words.astype("<u4").tobytes()).hexdigest()

    def matrices(self):
        a, d = self.a, len(self.grid)
        n = 48 * len(self.keys)
        words = torch.from_numpy(self.words.copy()).double()
        s = words[:d]
        end = d + d * (d + 1) // 2
        r = torch.zeros(d, d, dtype=torch.double)
        i, j = torch.triu_indices(d, d)
        r[i, j] = r[j, i] = words[d:end]
        h = words[end:].reshape(a, -1)
        scale = torch.tensor(self.grid, dtype=torch.double)
        mu = (s / n - 128) * scale
        cov = (r / n - torch.outer(s / n, s / n)) * torch.outer(scale, scale)
        C = ((6 * r[:a, a:] - h) / (6 * n)) * torch.outer(scale[:a], scale[a:])
        A, B = cov[:a, :a].clone(), cov[a:, a:].clone()
        for v in (A, B):
            penalty = 0.1 * v.diag().mean()
            if not penalty > 0:
                raise ValueError("empty variance")
            v.diagonal().add_(penalty)
        return mu[:a], mu[a:], A, B, C


class Scorer:
    def __init__(self, record):
        self.mx, self.my, A, B, C = record.matrices()
        self.L = torch.linalg.cholesky(A)
        self.right = torch.cholesky_solve(C.T, torch.linalg.cholesky(B)).T
        self.W = torch.cholesky_solve(self.right, self.L)

    def maps(self, x, y):
        def whiten(z):
            q = torch.linalg.solve_triangular(self.L, z.flatten(0, 1).T, upper=False)
            return q.T.reshape(len(z), -1)

        return whiten(x - self.mx), whiten((y - self.my) @ self.right.T)


def stress(lib):
    assert LIMIT * 1530**2 <= CAP < (LIMIT + 1) * 1530**2
    rng = np.random.default_rng(368)
    for n, a, b in ((1, 1, 1), (43, 24, 31), (34, 19, 36), (47, 72, 72), (LIMIT, 2, 3)):
        z = rng.integers(0, 256, (n, 6, a + b), dtype="u1")
        if n == LIMIT:
            z.fill(255)
        ref = reference(z, a)
        assert all(np.array_equal(raw(lib, z, a, k), ref) for k in (0, 1))
    assert ref.max() == LIMIT * 1530**2
    z = np.ones((8, 6, 4), dtype="u1")
    x = Record.make(lib, z, 2, (1.0,) * 4, [0])
    rejected = 0
    for op in (
        lambda: raw(lib, z[:, 1:], 2),
        lambda: raw(lib, np.empty((1821, 6, 2), np.uint8), 1),
        lambda: x.merge(x),
        lambda: x.remove(x),
        lambda: Record.make(lib, z, 2, x.grid, [0, 1]),
        lambda: x.merge(Record.make(lib, z, 2, (2.0,) * 4, [1])),
        lambda: Record(2, x.grid, x.keys, np.full_like(x.words, 2**32 - 1)),
        lambda: Scorer(x),
    ):
        try:
            op()
        except (ValueError, OverflowError):
            rejected += 1
        else:
            raise AssertionError("failed to reject invalid input")
    return rejected
