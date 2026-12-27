"""Replay the HIA gate on frozen training moments. Future scores are never opened."""
import ctypes
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys


BOUND = 1 << 53
BAD = (1 << 64) - 1
FILES = {
    "7131151": "b614d1baab43f79b1a89fd1c8c6b306beb6377cfd1b7fb3216264ad0b25e5499",
    "9217743": "e292e4014671dffbc82a04f2946399af9b020ab96d1a79e69e7c14e4777cd985",
}


def require(ok):
    if not ok:
        raise ValueError("moment gate")


def reference(d, s, k):
    if max(d, s) > BOUND or k not in (3, 4):
        return BAD
    if not s:
        return 2
    # Count half-integer thresholds met, using exact cross products.
    return 1 + sum(2 * k * max(0, d - s) >= (2 * i + 1) * s for i in range(7))


def verify(path, folder):
    digest = sha256(path.read_bytes()).hexdigest()
    require(digest == "75f8ea5ff1fc2f9139ff519b5c602d20d9b13f9ca0ed942d0c3b0835b5da5dff")
    call = ctypes.CDLL(str(path.resolve())).moment_weight
    call.argtypes = [ctypes.c_uint64] * 3
    call.restype = ctypes.c_uint64
    checks = invalid = ties = 0
    rng = [0, 1, 2, 3, 4, 5, 6, 7, 8, 11, BOUND - 1, BOUND, BOUND + 1, BAD]
    for d, s, k in product(rng, repeat=3):
        v = reference(d, s, k)
        require(call(d, s, k) == v)
        invalid += int(v == BAD)
        checks += 1
    for k, i, scale in product((3, 4), range(7), (1, 17, 1 << 44)):
        s = 2 * k * scale
        d = s + (2 * i + 1) * scale
        for x in (d - 1, d, d + 1):
            require(call(x, s, k) == reference(x, s, k))
            ties += 1
    selected = {}
    for seed, expected in FILES.items():
        raw = (folder / ("pairs" + seed + ".json")).read_bytes()
        require(sha256(raw).hexdigest() == expected)
        pairs = json.loads(raw)
        require(len(pairs) == 8192)
        hist = [[0] * 9 for _ in range(2)]
        for j, (d, s, k, w) in enumerate(pairs):
            require(0 <= min(d, s) <= max(d, s) <= BOUND)
            require(k == 3 + j // 4096)
            require(call(d, s, k) == w == reference(d, s, k))
            hist[j // 4096][w] += 1
        selected[seed] = hist
    return dict(library=digest, boundary=checks, invalid=invalid, half=ties,
                selected=selected, pairs=FILES)


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, separators=(",", ":")))
