"""Exact bounds and native/independent replay of the linear boundary compensator."""

import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random

import numpy as np
import torch

from rest_hia import (
    BAD,
    LEVELS,
    LIMITS,
    OBJECT,
    OFFSETS,
    benchmark,
    build,
    native,
    oracle,
    proof,
    quantize,
    restore,
)
from roll_audio import causal


def stress(obj):
    bounds = proof()
    lib = build(obj)
    rng = random.Random(12345)
    cases = list(product(*[(0, v) for v in LIMITS]))
    cases.append(tuple(OFFSETS))
    for i, v in enumerate(LIMITS):
        for x in (v + 1, 2**64 - 1):
            args = OFFSETS.copy()
            args[i] = x
            cases.append(tuple(args))
            assert oracle(*args) == BAD
    cases.extend(tuple(rng.randint(0, v) for v in LIMITS) for _ in range(10000))
    for row in cases:
        assert lib.rest_filter(*row) == oracle(*row)
    for use in (False, True):
        try:
            native(lib, np.array([[2**27 + 1]], dtype=np.uint32), use)
        except ArithmeticError:
            pass
        else:
            raise AssertionError("invalid block accepted")

    x = (
        torch.rand((10, 4096, 8), generator=torch.Generator().manual_seed(776), dtype=torch.double)
        - 0.5
    )
    x[0] = 0.0
    x[1:4] = 0.5
    x[2] *= -1
    x[3, ::2] *= -1
    x[4] = torch.where(x[4] >= 0, 0.5, -0.5)
    x[5] = (x[5] * 2**7).round().add(0.5) / 2**8
    reference = causal(x)[0]
    results = []
    for bits, bound in zip(LEVELS, bounds["bounds"]):
        codes = quantize(x, bits)
        q = native(lib, codes)
        assert np.array_equal(q, native(lib, codes, False))
        for i in (24, 32, 40, 48):
            b, c, d, e, f = OFFSETS[1:]
            for a, y in zip(codes[i].tolist(), q[i].tolist()):
                assert y == oracle(a, b, c, d, e, f)
                b, c, d, e, f = a, b, c, y, e
        values = restore(q, x.shape)
        assert values[0].eq(0).all()
        err = float((values - reference).abs().max())
        assert err <= bound
        results.append(dict(bits=bits, error=err, output=sha256(q.tobytes()).hexdigest()))
    times, digest = benchmark(lib, codes)
    assert digest == results[-1]["output"]
    return dict(
        object=OBJECT,
        ranges=bounds,
        cases=len(cases),
        count=x.numel(),
        steps=x.size(1),
        results=results,
        seconds=times,
    )


def validate(r):
    assert r["object"] == OBJECT and r["ranges"] == proof()
    assert r["count"] == 327680 and r["steps"] == 4096 and r["cases"] == 10077
    assert [row["bits"] for row in r["results"]] == list(LEVELS)
    times = np.array(r["seconds"])
    assert times.shape == (7, 2) and np.isfinite(times).all() and times.min() > 0
    for row, bound in zip(r["results"], proof()["bounds"]):
        assert 0 < row["error"] <= bound and len(bytes.fromhex(row["output"])) == 32
        print(row["bits"], row["error"], bound)
    print("median seconds C / HIA", np.median(times, 0))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--object", type=Path)
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    saved = Path("rest_filter.json")
    if args.object:
        r = stress(args.object)
        if args.save:
            args.save.write_text(json.dumps(r, allow_nan=False) + "\n")
        if saved.exists():
            assert r["results"] == json.loads(saved.read_text())["results"]
    else:
        r = json.loads(saved.read_text())
    validate(r)
