"""Exact numerators for the six-window author menu, with HIA v8 stable selection."""
import hashlib
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIMIT = 6 * 240**6


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def accumulate(c, s, a, both, z, den, hits, n):
    # All 16 programs share the previous denominator. No rounded rate.
    well = both(c("le", z, a("mul", 5, den)), c("le", hits, n))
    value = a("add", a("mul", z, n), a("mul", hits, den))
    return s(well, value, -1)


def best(c, s, a, both, *scores):
    top, index = scores[0], 0
    for i, score in enumerate(scores[1:], 1):
        better = c("gt", score, top)
        index = s(better, i, index)
        top = s(better, score, top)
    return index


def build(tmp):
    path = HERE.parents[1] / "cell-r10/hia/kernel.py"
    assert digest(path) == "17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426"
    spec = importlib.util.spec_from_file_location("kernel", path)
    k = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k)
    k.kernels.clear()
    k.port("accumulate", dict(z=(0, 5 * 240**5), den=(1, 240**5), hits=(0, 240), n=(1, 240)),
           False, accumulate, lambda z, d, h, n: z*n + h*d if h <= n and z <= 5*d else -1)
    for length in (5, 16):
        k.port("choose" + str(length), {f"z{i}": (0, LIMIT) for i in range(length)},
               False, best, lambda *z: z.index(max(z)))
    f = k.build(tmp, tmp)
    assert f["accumulate"](5*240**5, 240**5, 240, 240) == LIMIT < 2**63
    assert f["accumulate"](6, 1, 0, 1) == -1
    assert f["accumulate"](0, 1, 2, 1) == -1
    assert f["accumulate"](0, 0, 0, 1) == -1
    for length in (5, 16):
        select = f["choose" + str(length)]
        for mask in range(1 << length):
            scores = [LIMIT if mask & (1 << i) else 0 for i in range(length)]
            assert select(*scores) == scores.index(max(scores))
    return f
