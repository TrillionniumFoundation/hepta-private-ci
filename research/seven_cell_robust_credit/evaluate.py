"""Fit on A, select on B, and write action masks for a cold consumer."""
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

MAX = (1 << 64) - 1
SOURCES = ("digits", "breast_cancer", "wine", "iris")
SIZES = (1797, 569, 178, 150)
ARMS = ("never", "always", "parent", "b_constant", "b_threshold",
        "r0", "r1", "r2", "coarse", "shift", "ungated")
THRESHOLDS = tuple(sum(1 << i for i in range(32) if i // 4 <= t)
                   for t in range(8))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def native(path):
    api = ctypes.CDLL(str(path.resolve())).local_credit
    api.argtypes = [ctypes.c_uint64] * 5
    api.restype = ctypes.c_uint64
    return api


def inputs(path):
    x = np.load(path, allow_pickle=False)
    require(x.shape == (4, 32, 2, 4, 32, 4) and x.dtype == "<i4", "input format")
    require(np.all((0 <= x) & (x <= 2048)) and not x[..., :4, :].any(), "domain")
    for i, size in enumerate(SIZES):
        r, a, b = (size * t // 100 for t in (40, 65, 80))
        require(np.all(x[i, ..., 0].sum(-1) == [a-r, b-a, size-b, a-r]), "denominator")
    n, w, l, hit = x[..., :3, :, :].transpose(5, 0, 1, 2, 3, 4)
    require(np.all((w <= n-hit) & (l <= hit)), "inconsistent outcomes")
    a, shifted = x[:, :, :, 0], x[:, :, :, 3]
    require(np.array_equal(a[..., (0, 3)], shifted[..., (0, 3)])
            and np.array_equal(a.sum(-2), shifted.sum(-2))
            and np.all(shifted[..., 1]+shifted[..., 2] <= shifted[..., 0]), "shift")
    return x


def ref(n, w, l, old, k):
    if not (0 <= w <= w+l <= n <= 4096 and 0 <= k <= 4096 and old in (0, 1)):
        return MAX
    # Sort favorable signed evidence first and replace the largest k by -1.
    support, oppose = (l, w) if old else (w, l)
    values = [1] * support + [0] * (n-w-l) + [-1] * oppose
    delta = 16 * (sum(values[k:]) - min(n, k)) + (n if old else -n)
    return old ^ int(delta > 0)


def gain(table, mask):
    return sum(16*(w-l)-n for i, (n, w, l, _) in enumerate(table) if mask >> i & 1)


def fit(a, b, shifted, step):
    parent = max(THRESHOLDS, key=lambda m: gain(a, m))
    baseline = gain(b, parent)
    masks = [0, 2**32-1, parent, (2**32-1 if gain(b, 2**32-1) > 0 else 0),
             max(THRESHOLDS, key=lambda m: gain(b, m))]
    proposals = []
    for evidence, k, width in ((a, 0, 1), (a, 1, 1), (a, 2, 1), (a, 1, 4), (shifted, 1, 1)):
        candidate = 0
        for i in range(0, 32, width):
            n, w, l, _ = map(sum, zip(*evidence[i:i+width], strict=True))
            args = (n, w, l, (parent >> i) & 1, k)
            action = step(*args)
            require(action == ref(*args) and action in (0, 1), "kernel mismatch")
            candidate |= action * ((1 << width)-1) << i
        proposals.append(candidate)
        masks.append(candidate if gain(b, candidate) > baseline else parent)
    return masks + [proposals[1]], proposals


def prepare(counts, lib, dest):
    data = inputs(counts)
    step = native(lib)
    rows = []
    for i, seed, metric in np.ndindex(data.shape[:3]):
        a, b, _, shift = data[i, seed, metric].tolist()
        masks, offers = fit(a, b, shift, step)
        rows.append([i, seed, metric, masks, offers])
    payload = dict(counts=sha256(data.tobytes()).hexdigest(),
                   library=sha256(lib.read_bytes()).hexdigest(), rows=rows)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    with dest.open("xb") as f:
        f.write(raw)
    print(sha256(raw).hexdigest())


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
