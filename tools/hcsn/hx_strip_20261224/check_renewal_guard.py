"""Check the screening bounds, final classes and optional indexed native replay."""

import argparse
import json
from pathlib import Path
import numpy as np
import torch
import renewal_guard as g
from renewal_bounds import bounds


def native(path):
    rng = np.random.default_rng(13128)
    first = rng.uniform(-1.2, 1.2, (8, 37, 24))
    net = g.r.a.Encoder(101, 0.25).double()
    lib = g.build(path)
    w = torch.randn((2, 192, 20), dtype=torch.double, generator=torch.Generator().manual_seed(421))
    b = torch.zeros((2, 20), dtype=torch.double)
    u, v = [
        g.layer(net.blocks[1], g.tensor(g.h.roll(lib, first, 0, a, 718)[0]), net.offset)
        for a in (0, 1)
    ]
    du = np.ascontiguousarray(
        g.mean_radius(np.zeros((8, 24))) @ np.abs(net.blocks[1].weight.numpy()).T + 1e-11
    )
    du += 0.002
    for n in [0, 2, 4, 32, 256]:
        f, events, _ = g.h.roll(lib, u, n, 0, 718)
        d, e, _ = g.h.roll(lib, v, n, 1, 718)
        score = g.scores(d, w, b)
        _, radius, dist = g.screen(lib, v, d, du, e, n, 718, w, score)
        assert np.all(np.abs(f - d) <= radius)
        exact = g.scores(f, w, b)
        assert torch.all((exact - score).abs() <= dist)
        if n:
            assert radius.max() > 0.003
        for inds in [[0], [36], [0, 2, 25, 36], list(range(37))]:
            mask = torch.zeros(37, dtype=torch.bool)
            mask[inds] = True
            alt = g.subset(lib, first, net, n, 718, mask, w, b)
            assert (alt - exact[:, mask]).abs().max() < 1e-9


def verify():
    b = bounds()
    assert b["b"] < 5.77e-7 and b["a"] < 3.33e-7
    assert b["price"] + 1.0 / 2**30 < 5.15e-7 and b["hit"] < 3.31e-7
    src = json.loads(Path("renewal_shd.json").read_text())
    data = json.loads(Path("renewal_guard.json").read_text())
    lost = []
    for v, r in zip(data, src, strict=True):
        assert v["id"] == r["id"] and v["test"] == r["test"]
        for a, c in zip(v["cases"], r["cases"], strict=True):
            assert a["n"] == c["n"] and a["final"] == c["predictions"][0]
            assert len(a["lost"]) == sum(c["flip"])
            lost.extend((v["id"], a["n"], x) for x in a["lost"])
            assert 0 <= a["signal"] <= 1 and 0 <= a["score"] <= 1
            assert max(a["risk"]) <= a["subset"] <= sum(a["risk"]) <= 2 * v["test"]
            assert c["sample"] <= a["ambiguous"] <= v["test"]
            assert np.all(np.array(a["seconds"]) > 0)
    assert len(lost) == 1
    key, n, x = lost[0]
    assert (key, n, x["index"], x["label"]) == ("fold_4_direct_65", 4, 118, 19)
    assert (
        x["flagged"] and not x["event"] and x["fixed"][0] == [11, 5] and x["double"][0] == [5, 11]
    )
    for j in range(4):
        rows = [q["cases"][j] for q in data]
        print(
            rows[0]["n"],
            *[sum(v[k] for v in rows) for k in ("ambiguous", "subset")],
            np.sum([v["seconds"] for v in rows], 0)
        )
    print(
        "fraction",
        sum(v["subset"] for q in data for v in q["cases"]) / (4 * sum(q["test"] for q in data)),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--object", type=Path)
    args = p.parse_args()
    verify()
    if args.object:
        with torch.no_grad():
            native(args.object)
