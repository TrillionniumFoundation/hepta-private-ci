"""Compare true row-selective execution with dense and identical packed C arithmetic."""

import argparse
import json
from statistics import median
import sys
from time import process_time
from pathlib import Path

import torch
import numpy as np
from hia_score import (
    build,
    model,
    features,
    geometry,
    SEEDS,
    fit_double,
    collect,
    edit,
    weights,
    OBJECT,
    limits,
    HERE,
)
from score_adapter import digest
from score_route import ScoreRouter, raw8


def route_test(lib, scores, adapter, reference):
    net = ScoreRouter(lib, adapter)
    x = scores.astype(float)
    layouts = ((8,), (12,), (16,), (8, 16), (8, 12, 16))

    def baseline():
        return (x @ net.W.T + net.b).argmax(1)

    y = baseline()
    assert digest(y.astype("u1").tobytes()) == reference
    funcs = [(mode, levels) for mode in (False, True) for levels in layouts] + [(None, None)]
    costs = {v: [] for v in funcs}
    path = {}
    for j in range(9):
        for mode, levels in funcs[j:] + funcs[:j]:
            now = process_time()
            if levels:
                z, rows = net.classify(scores, levels, mode)
            else:
                z = baseline()
            duration = process_time() - now
            assert np.array_equal(z, y)
            if levels:
                assert path.setdefault(levels, rows) == rows
            costs[mode, levels].append(duration)
    return dict(
        baseline=median(costs[None, None]),
        pred=reference,
        paths=[
            dict(
                bits=levels,
                rows=path[levels],
                calls=sum(
                    n * (200 if b == 8 else 400)
                    for n, b in zip(path[levels][:-1], levels, strict=True)
                ),
                cpu_C=median(costs[False, levels]),
                cpu_HIA=median(costs[True, levels]),
            )
            for levels in layouts
        ],
    )


def stress(lib):
    rng = np.random.default_rng(78)
    x = rng.integers(0, 256, size=(700, 20), dtype="u1")
    W = rng.integers(0, 256, size=(20, 20), dtype="u1")
    for mat in (x, W):
        mat[0] = 0
        mat[1] = 255
    result = (x.astype("i8") - 128) @ (W.astype("i8") - 128).T
    for mode in (0, 1):
        assert np.array_equal(raw8(lib, x, W, mode), result)
    return int(result.size)


@torch.no_grad()
def run(root, lib):
    import chart_device as m

    tested = limits(lib) + stress(lib)
    base = m.Learnable(70).float()
    x, y, e, z, h = features(root, "bands")
    original = json.loads((HERE / "score_results.json").read_bytes())
    rows = []
    for seed, prior in zip(SEEDS, original, strict=True):
        assert prior["seed"] == seed
        net = model(base, m, "hcsn", seed)
        A, Y = geometry(net, m, x, y, seed, 0)
        a = A.flatten(1)
        E = torch.cat([net.encode(v) for v in e.split(256)])
        for r, name in ((0.005, "standard"), (0.0005, "changed")):
            W, b = fit_double(a, Y, r, False)
            H = torch.nn.functional.linear(torch.cat((a, E)), W.float(), b.float())
            stat = collect(H[: len(y)], y).float()
            op = edit(stat)
            adapter = torch.cat([op.transform.T, op.offset[:, None]], 1).float().numpy()
            if seed == 11 and name == "standard":
                assert np.array_equal(weights()[1], adapter)
            scores = H[len(y) :].numpy()
            reference = prior[name]["predictions"]["f32"]["pred"]
            row = route_test(lib, scores, adapter, reference)
            print(seed, r, [v["rows"] for v in row["paths"]], file=sys.stderr, flush=True)
            rows.append(dict(seed=seed, r=r, **row))
    return dict(hia=OBJECT, stress=tested, rows=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--object", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    print(json.dumps(run(args.root, build(args.object)), allow_nan=False, separators=(",", ":")))
