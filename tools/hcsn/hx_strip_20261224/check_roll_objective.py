"""Derivative, cost and actor-pair audit for matched assignment fits."""

import numpy as np
import torch
import roll_objective as m
from check_roll_calibrate import contrast
import roll_switch as sw


def oracle():
    torch.set_num_threads(1)
    rng = np.random.default_rng(3701)
    x = np.tile([1.0, -1.0], (6, 3))
    obs = (x, x[:, ::-1].copy())
    a, b = [rng.normal(size=(6, 6, 3, d)) for d in (4, 3)]
    v = rng.normal(size=12)
    for k in m.OBJECTIVES:
        fns = [m.Match(a, b, obs, k, eng) for eng in m.ENGINES]
        for w in (np.zeros(12), v * 0.05, v * 150):
            for ix in (None, np.array([3, 0])):
                f, g = fns[0](w, ix)
                for fn in fns[1:]:
                    l, h = fn(w, ix)
                    assert np.isclose(l, f, atol=1e-8, rtol=1e-10)
                    assert np.allclose(g, h, atol=1e-10, rtol=1e-10)
                e = 1e-5
                fd = (fns[0](w + e * v, ix)[0] - fns[0](w - e * v, ix)[0]) / (2 * e)
                assert np.isclose(g @ v, fd, atol=1e-6, rtol=1e-6)


def summary():
    data = [sw.read(f"roll_objective_{i}") for i in range(5)]
    ext = sw.read("roll_rav")["keys"]
    for i, doc in enumerate(data):
        assert doc["seed"] == m.rb.SEEDS[i]
        assert sorted(map(tuple, doc["order"])) == sorted(m.JOBS)
        old = sw.read(f"roll_fast_bits_{i}")["data"]
        for path, loss, engine, solver in m.JOBS:

            def line(name):
                return doc["rows"][".".join((path, loss, name, solver))]

            v = line(engine)
            ref = line("numpy")
            assert v["weight_error"] < 1e-7
            assert v["temp"] == np.argmin(v["loss"]) and v["val"] == min(v["loss"])
            assert v["calls"] == ref["calls"] and np.allclose(v["loss"], ref["loss"])
            assert abs(v["train"] - ref["train"]) < 1e-8
            assert min(v[k] for k in ("cpu", "wall", "keys", "prepare", "solve", "select")) > 0
            assert abs(v["cpu"] - sum(v[k] for k in ("keys", "prepare", "solve", "select"))) < 1e-9
            if solver == "lb8":
                assert v["iter"] <= 8 and v["calls"] > v["iter"]
                assert ref["digest"] == old[path]["rows"][loss + "_8"]["digest"]
                prior = ext[path][loss + "_8"][i]
                assert abs(v["external"]["top"] - np.mean(prior["fair"]) / 48) < 1e-9
            else:
                assert v["iter"] == v["calls"] == int(solver.split("i")[-1].lstrip("a"))
            for q, n in (("source", 27), ("external", 24)):
                assert np.shape(v[q]["people"]) == (n,)
                assert np.allclose(v[q]["people"], ref[q]["people"])
                assert abs(v[q]["nll"] - ref[q]["nll"]) < 1e-7

    for p in m.wk.PATHS:

        def rows(k, l="joint", e="numpy"):
            return [doc["rows"][".".join((p, l, e, k))] for doc in data]

        def normal(items, q):
            return np.mean([v[q]["people"] for v in items], axis=0)

        for k in m.SOLVERS:
            for l in m.OBJECTIVES:
                a, b, c = [rows(k, l, e) for e in m.ENGINES]
                print(
                    p,
                    k,
                    l,
                    "paired time ratios",
                    *[
                        np.median([x[s] / y[s] for x, y in zip(c, b)])
                        for s in ("cpu", "wall", "solve")
                    ],
                    "cutoffs",
                    *[sum(x["val"] <= z for x in a) for z in (0.50, 0.45)],
                )
                for q in ("source", "external"):
                    print(
                        p,
                        k,
                        l,
                        q,
                        "vs joint8",
                        contrast(100 * (normal(rows("lb8"), q) - normal(a, q))),
                    )
        for cost in ("cpu", "solve"):
            print(
                p,
                cost,
                "pooled",
                np.median(
                    [
                        v[cost] / u[cost]
                        for k in m.SOLVERS
                        for l in m.OBJECTIVES
                        for v, u in zip(rows(k, l, "auto"), rows(k, l, "tensor"))
                    ]
                ),
            )
        for k in ("a12", "a72", "mini72"):
            base = rows("lb8")
            for limit in (0.5, 0.45):
                ratios = [
                    v["cpu"] / u["cpu"]
                    for u, v in zip(base, rows(k))
                    if max(u["val"], v["val"]) <= limit
                ]
                print(p, limit, k, "both", len(ratios), np.median(ratios) if ratios else None)


if __name__ == "__main__":
    oracle()
    summary()
