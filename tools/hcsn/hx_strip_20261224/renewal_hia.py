"""Independent integer reference and host for table-free HIA renewal kernels."""

import ctypes as ct
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
from renewal_fixed import ALPHA, BETA, CENTER, DELTA, GAMMA, MAXPOP, PACK, Q, REJECT

OBJECT = "d44669c6bb79986c8cb7671450b4cdf2ffc80cc69affc6c417c3d749e037b78e"


def nearest(a, d):
    k, m = divmod(a, d)
    return k + (2 * m >= d)


def quote(b, u):
    if not 0 <= b <= Q or not 0 <= u <= 48 * Q:
        return REJECT
    x = CENTER - u - nearest(7 * b, 20)
    y = nearest(abs(x), 128)
    z = Q
    for k in reversed(range(1, 8)):
        z = Q - nearest(y * z, k * Q)
    for _ in range(7):
        z = nearest(z * z, Q)
    z2 = nearest(z * z, Q)
    if x < 0:
        return (27 * Q // 64) * PACK + Q - nearest(3 * z2, 8)
    z3 = nearest(z * z2, Q)
    z4 = nearest(z2 * z2, Q)
    d2, d3, d4 = [nearest(x * v, Q) for v in (z2, z3, z4)]
    equity = (
        Q
        - nearest(ALPHA * z, Q)
        + nearest(BETA * z3, Q)
        + nearest(GAMMA * z4, Q)
        + nearest(DELTA * d4, Q)
    )
    S = nearest(9 * equity + 27 * (z3 + 3 * d3), 64)
    hit = nearest(5 * z2 + 4 * d2, 8)
    assert 0 <= S <= 9 * Q // 16 and 0 <= hit <= Q
    return S * PACK + hit


def mean(b, a, p):
    s, f = divmod(p, PACK)
    if max(b, a, f) > Q or s > 9 * Q // 16:
        return REJECT
    h = nearest(f * a, Q)
    return nearest(4 * b + 16 * s + 3 * h, 16) * PACK + nearest(Q + a - 2 * h, 2)


def fire(b, r, n, p, counts):
    s, f = divmod(p, PACK)
    h, l = divmod(counts, PACK)
    if b > Q or s > 9 * Q // 16 or f > Q or not 1 <= n <= MAXPOP or not h <= r <= n - l:
        return REJECT
    return nearest(4 * b + 16 * s + 3 * nearest(h * Q, n), 16) * PACK + r - h + l


def interface(obj, host=False):
    path = Path(obj).absolute()
    if sha256(path.read_bytes()).hexdigest() != OBJECT:
        raise ValueError("object build mismatch")
    with TemporaryDirectory() as td:
        so = Path(td) / "renewal.so"
        cpp = (
            Path(__file__).with_name("renewal_guard.cpp")
            if host == "guard"
            else Path(__file__).with_suffix(".cpp")
        )
        src = [str(cpp)] if host else []
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O3",
                "-fno-math-errno",
                "-ffp-contract=off",
                "-shared",
                "-fPIC",
                *src,
                str(path),
                "-o",
                str(so),
            ],
            check=True,
        )
        handle = ct.CDLL(str(so))
    for name, arity in (("price", 2), ("mean", 3), ("fire", 5)):
        fn = getattr(handle, "renewal_" + name)
        fn.argtypes = [ct.c_uint64] * arity
        fn.restype = ct.c_uint64
    return handle


def checksum(lib=None):
    rng = np.random.default_rng(3225)
    values = [0, 1, Q // 2, Q - 1, Q, Q + 1, PACK - 1, PACK, (1 << 63) - 1, 1 << 63, (1 << 64) - 1]
    out = sha256()
    sizes = [0, 0, 0]
    bad = [0, 0, 0]

    def check(k, *args):
        expected = (quote, mean, fire)[k](*args)
        if lib is not None:
            result = (lib.renewal_price, lib.renewal_mean, lib.renewal_fire)[k](*args)
            assert result == expected, (k, args, expected, result)
        out.update(struct.pack("<Q", expected))
        bad[k] += int(expected == REJECT)
        sizes[k] += 1
        return expected

    for b in values:
        for u in values + [48 * Q, 48 * Q + 1]:
            check(0, b, u)
        for v in values:
            for w in values:
                check(1, b, v, w)
    for arg in values + [MAXPOP, MAXPOP + 1]:
        for j in range(5):
            z = [Q // 2, 4, 8, 3 * Q * PACK // 8 + Q // 2, 3 * PACK + 2]
            z[j] = arg
            check(2, *z)
    for n in [1, 2, 4, 8, 21]:
        for r in range(n + 1):
            for h in range(r + 2):
                for l in range(n - r + 2):
                    check(2, Q, r, n, 9 * Q * PACK // 16 + Q, h * PACK + l)
    for b in [0, Q // 2, Q]:
        mid = CENTER - nearest(7 * b, 20)
        for u in range(mid - 257, mid + 258):
            check(0, b, u)
    for _ in range(16384):
        b, a, u, n = map(int, rng.integers([Q + 1, Q + 1, 48 * Q + 1, MAXPOP]))
        n += 1
        p = check(0, b, u)
        check(1, b, a, p)
        r = int(rng.integers(n + 1))
        h, l = map(int, rng.integers([r + 1, n - r + 1]))
        check(2, b, r, n, p, h * PACK + l)
    return dict(calls=sizes, invalid=bad, sha=out.hexdigest())


def setup(lib):
    ary = np.ctypeslib.ndpointer
    buf = ary(dtype=np.float64, flags=("C_CONTIGUOUS", "ALIGNED"))
    mut = ary(dtype=np.float64, flags=("C_CONTIGUOUS", "ALIGNED", "WRITEABLE"))
    counts = ary(dtype=np.uint32, flags=("C_CONTIGUOUS", "ALIGNED", "WRITEABLE"))
    lib.prices.argtypes = [buf, buf, mut, ct.c_int]
    lib.roll.argtypes = [buf, mut, counts, mut, *[ct.c_int] * 5, ct.c_uint64]
    lib.rate_control.argtypes = lib.prices.argtypes
    lib.draw_control.argtypes = [
        buf,
        counts,
        ary(dtype=np.int32, flags=("C_CONTIGUOUS", "ALIGNED", "WRITEABLE")),
        ct.c_int,
        ct.c_int,
        ct.c_int,
        ct.c_uint64,
    ]
    return lib


def vector(x):
    return np.require(x, dtype=np.float64, requirements=("C", "A"))


def prices(lib, u, b):
    u, b = vector(u), vector(b)
    if u.shape != b.shape or not 0 < u.size <= 10_000_000:
        raise ValueError("invalid price dimensions")
    rate = np.empty(u.shape + (2,))
    code = lib.prices(u, b, rate, u.size)
    if code:
        raise ValueError(f"invalid price domain {code}")
    return rate


def roll(lib, drive, n, hia, seed, state=None, offset=0):
    u = vector(drive)
    if u.ndim < 2 or any(k < 1 for k in u.shape) or u.size > 2**27:
        raise ValueError("invalid drive dimensions")
    t = u.shape[0]
    if (
        type(n) != int
        or not 0 <= n <= MAXPOP
        or n % 2
        or hia not in (0, 1)
        or type(offset) != int
        or not 0 <= offset <= 2**25 - t
        or type(seed) != int
        or not 0 <= seed < 2**64
    ):
        raise ValueError("invalid configuration")
    shape = (2, *u.shape[1:])
    if state is None:
        state = np.full(shape, 0.5)
        if n:
            state[1] = n // 2
    else:
        state = np.array(state, dtype=np.float64, order="C", copy=True)
        if state.shape != shape:
            raise ValueError("invalid state dimensions")
    signal = np.empty(u.shape, dtype=np.float64)
    events = np.empty(u.shape, dtype=np.uint32)
    code = lib.roll(u, signal, events, state, u.size // t, t, offset, n, int(hia), seed)
    if code:
        raise ValueError(f"invalid rollout {code}")
    return signal, events, state
