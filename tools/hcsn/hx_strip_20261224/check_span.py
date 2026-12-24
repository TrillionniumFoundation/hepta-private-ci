"""Independent tests of the supervised subspace and the archived matched runs."""

from statistics import mean, median, stdev
import random
import json
import numpy as np
from check_chart import load, digest
from span_package import build_span, SPAN_ARMS


def numeric():
    rng = np.random.default_rng(59300)
    for n, d, k in [(8, 25, 10), (97, 23, 8), (120, 64, 34)]:
        x = rng.normal(size=(n, 8, d))
        x -= x.mean(0)
        x[:, :, -1] = x[:, :, 0]
        y = rng.normal(size=(n, 10))
        h = x.reshape(-1, d)
        V = h.T @ h / len(h) + 0.005 * np.eye(d)
        C = np.column_stack([x[:, t, :].T @ y / n for t in range(8)])
        L = np.linalg.cholesky(V)
        D = np.linalg.solve(L, C)
        u, s, vh = np.linalg.svd(D, full_matrices=False)
        G = np.linalg.solve(L.T, u[:, :k])
        W = G @ (G.T @ C)
        obj = np.trace(W.T @ V @ W) - 2 * np.trace(W.T @ C)
        np.testing.assert_allclose(obj, -np.sum(s[:k] ** 2), rtol=1e-11)
        np.testing.assert_allclose(G.T @ V @ G, np.eye(k), atol=1e-11)
        values, E = np.linalg.eigh(D @ D.T)
        Q = E[:, -k:] @ np.linalg.qr(rng.standard_normal((k, k)))[0]
        np.testing.assert_allclose(np.linalg.norm(Q.T @ D) ** 2, -obj, rtol=1e-11)


def verify():
    r = load("span_t4")
    raw = json.dumps(r, separators=(",", ":"), allow_nan=False).encode()
    assert (
        digest(build_span().encode())
        == "73ec3ac8bf3f162db5ed4cab9f8475fe345d4684688e25dd9a655f48bd10f1c5"
    )
    assert (
        digest(raw) == "36120c3f92ea2f823f13cea76ba87e208252ec84785bd2033f04394a32a57894"
        and len(raw) == 28569
    )
    ref = load("grow_t4")
    for k in ("n", "v", "test", "device", "torch", "cuda", "dataset", "checks"):
        assert r[k] == ref[k]
    expected = []
    for seed in (11, 37, 83, 127, 211):
        order = SPAN_ARMS.copy()
        random.Random(seed).shuffle(order)
        expected.extend((seed, k) for k in order)
    rows = r["results"]
    by = {(v["seed"], v["mode"]): v for v in rows}
    assert [(v["seed"], v["mode"]) for v in rows] == expected
    for row in rows:
        src, kind, a = row["mode"].split("_")
        assert row["device"] == "cuda" and row["parameters"] == (4940 if src == "local" else 4843)
        assert 0 <= row["correct"] <= 10000 and len(bytes.fromhex(row["pred"])) == 32
        h = row["history"]
        assert [e for e, n, t in h] == ([0] if a != "bp" else []) + (
            list(range(1, 13)) if a in ("bp", "tune") else []
        )
        assert all(0 <= n <= 5000 and t > 0 for e, n, t in h)
        assert all(u[2] < v[2] for u, v in zip(h, h[1:]))
        assert {
            str(k): next(e for e, n, t in h if n >= 50 * k)
            for k in (90, 95, 97, 98)
            if max(n for e, n, t in h) >= 50 * k
        } == {k: z[0] for k, z in row["marks"].items()}
        for e, correct in row["marks"].values():
            if e == h[-1][0]:
                assert correct == row["correct"]
        p = row["program"]
        if a == "bp":
            assert p is None
            continue
        assert 0 < p["fraction"] <= p["optimum"] + 1e-9 <= 1.000001
        assert p["orthogonal"] < 1e-8 and p["fit"] < 1e-9
        assert p["design"] < 1e-3 and p["write"] < 3e-4
        if a != "random":
            assert abs(p["fraction"] - p["optimum"]) < 1e-9
        if a == "tune":
            x = by[row["seed"], "local_boundary_write"]
            assert p == x["program"] and h[0][:2] == x["history"][0][:2]
    for name in SPAN_ARMS:
        c = [t for t in rows if t["mode"] == name]
        acc = [t["correct"] / 100 for t in c]
        print(
            name,
            "test,sd,val,fit,query,peak",
            mean(acc),
            stdev(acc),
            mean(t["history"][-1][1] / 50 for t in c),
            median(t["history"][-1][2] for t in c),
            median(t["query"] for t in c) * 1e3,
            max(t["peak"] for t in c) / 2**20,
        )
        for k in [90, 95, 97, 98]:
            passed = [t for t in c if str(k) in t["marks"]]
            if passed:
                times = [next(t for e, n, t in v["history"] if n >= 50 * k) for v in passed]
                print(
                    k, len(times), median(times), mean(t["marks"][str(k)][1] / 100 for t in passed)
                )
        if c[0]["program"]:
            print("fraction", mean(t["program"]["fraction"] for t in c))
    print(
        "worst",
        {
            k: max(v["program"][k] for v in rows if v["program"])
            for k in ("design", "write", "orthogonal")
        },
    )


if __name__ == "__main__":
    numeric()
    verify()
