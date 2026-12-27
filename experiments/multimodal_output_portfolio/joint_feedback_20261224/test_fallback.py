"""Causal exposure and projection tests, requiring no corpora."""
from itertools import product
import numpy as np
from ewt_blend import solve, mix, FLOOR
from fallback_offer import Reader, ARMS, dates, code, markers
from resource_opt import require


def run():
    rng = np.random.default_rng(82732)
    x = rng.uniform(.0001, 1., (1300, 3))
    w, gap, obj = solve(x)
    mesh = np.array([(a, b, 80-a-b) for a, b in product(range(81), repeat=2) if a+b <= 80])/80.
    require((-np.log(x @ mesh.T)).mean(0).min() >= obj-1.e-9, "grid")
    flat = np.ones(27)/27
    mixed = mix(w, flat, np.eye(27)[0], np.eye(27)[1])
    require(abs(mixed.sum()-1.) < 1.e-12 and mixed.min() >= FLOOR/27, "mass")
    signal = rng.random((2, 8, 111))
    signal[:, :, :27] = np.eye(27)[np.repeat([[1], [4]], 8, 1)]
    signal[0, :, 27:] = .0001
    signal[1, :, 27:91] = .8
    signal[1, :, 95:] = np.arange(8)[None, :, None]*.125
    training = np.repeat(signal[:1], 100, axis=0)
    cuts = markers(training)
    rows = {"cut": np.array([[r["center"], *r["limits"]] for r in cuts])}
    for i, t in enumerate(dates()):
        rows[f"keys{i}"] = code(np.full((1, t), 4))
        rows[f"known{i}"] = code(np.full((1, t), 1))
        rows[f"count{i}"] = np.eye(27)[np.full((1, 8), 8)]
        rows[f"leak_6101_{i}"] = np.eye(27)[np.full((1, 8), 14)]
    old = np.zeros((2, 378))
    old[:, :216] = 1./27.
    for r in (286, 308, 378):
        old[:, r-6:r] = 1./6.
    book = Reader(rows, "leak", 6101)
    for j, t in enumerate(dates()):
        cur = signal[:, :t]
        for tag in ARMS:
            out = book.edit(tag, cur, old)
            if tag != "all":
                require(np.array_equal(out[0], old[0]), "known and in-range")
            expect = 8 if tag == "count" else 14 if tag in ("blend", "joint", "all") else 0
            require((out[1, :216].reshape(8, 27).argmax(-1) == expect).all(), "text")
            if tag in ("joint", "mean", "last", "all"):
                v = (t-1)*(.125 if tag in ("last", "all") else .0625)
                require((out[1, 308:372] == v).all() and (out[1, 216:280] == .8).all(), "sensor")
            if tag != "all":
                require(np.array_equal(out[:, 286:302], old[:, 286:302]), "energy retained")
            require(np.array_equal(book.trace(tag, signal, np.repeat(old[:, None], 4, 1))[:, j], out),
                    "same visible input")
    print("fallback tests passed", gap)


if __name__ == "__main__":
    run()
