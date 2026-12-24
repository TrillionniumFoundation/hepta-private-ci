"""Independent low-dimensional constraints, regularization counterexample, SHD score replay."""

from hashlib import sha256
import json
from pathlib import Path
from statistics import median, mean
import torch
from score_select import choose
from score_edit import collect, edit
from check_shd import SEEDS


def independent(x, y, r):
    Y = torch.nn.functional.one_hot(y).double()
    p = Y.mean(0)
    M = Y.T @ x / Y.sum(0)[:, None]
    eye = torch.eye(x.shape[1], dtype=x.dtype)
    W = torch.linalg.solve(x.T @ x / len(x) + r * eye, x.T @ Y / len(x))
    err = x - Y @ M
    U = torch.linalg.solve(err.T @ err / len(x) + r * eye, M.T)
    c = p.log() - 0.5 * (M * U.T).sum(1)
    return W, p, U, c


def impossible():
    # The first column stays fixed, the unobserved block changes.
    h = torch.tensor([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], dtype=torch.double)
    r = 0.005
    y = torch.arange(2).repeat_interleave(4)
    pair = []
    for a in (0.0, 0.7):
        T = torch.tensor([[1, 0.5, 0], [0.5, 1, a], [0, a, 1]], dtype=h.dtype)
        mu = 0.45 * (T[:, 0] + r * torch.tensor([1, 0, 0], dtype=h.dtype))
        Z = h @ torch.linalg.cholesky(T - mu.outer(mu)).T
        X = torch.cat((Z + mu, Z - mu))
        torch.testing.assert_close(X.T @ X / 8, T, atol=1e-14, rtol=0)
        W, p, U, c = independent(X, y, r)
        K = collect(X @ W + p, y)
        _, _, new, _ = independent(X, y, 0.0005)
        pair.append((W, p, U, c, K, new))
    for a, b in zip(pair[0][:-1], pair[1][:-1], strict=True):
        torch.testing.assert_close(a, b, atol=1e-13, rtol=0)
    diff = (pair[0][-1] - pair[1][-1]).abs().max()
    assert diff > 1e-4
    print("shifted-penalty component gap", float(diff))


def algebra():
    gen = torch.Generator().manual_seed(725)
    for n, d, k in [(15, 45, 4), (300, 8, 7), (300, 17, 20)]:
        y = torch.randint(0, k, (n,), generator=gen)
        y[:k] = torch.arange(k)
        z = torch.randn(n, d, dtype=torch.double, generator=gen)
        z[:, 0] = z[:, 1]
        x = z - z.mean(0)
        for r in (0.0005, 0.005, 0.1):
            W, p, U, b = independent(x, y, r)
            S = x @ W + p
            E = edit(collect(S, y))
            x2 = torch.randn(100, d, dtype=x.dtype, generator=gen)
            torch.testing.assert_close(E.apply(x2 @ W + p), x2 @ U + b, atol=1e-6, rtol=2e-8)
            for a in (0.0, 0.5, 1.0):
                L = E.mix(a)
                T, c = L.fold(W.T, p)
                torch.testing.assert_close(x2 @ T.T + c, L.apply(x2 @ W + p), atol=1e-7, rtol=1e-7)
                J = L.apply(S)
                assert abs(J[torch.arange(n), y].mean() - J.mean() - 1) < 1e-7
    for values in ([1.0, 0.0], [0.5, 0.0, float("nan")], [0.1, 0.4, 0.1], [1.0, 0.0, 0.0]):
        try:
            edit(torch.tensor(values))
        except ValueError:
            pass
        else:
            raise AssertionError("invalid packet accepted")


def data(p):
    return json.loads(Path(p + ".json").read_bytes())


def review():
    for name, digest in [
        ("score_rule", "96028cb185486790283dc9036e9a1dfdd53bbfed60e77e06c1b24e528f2d84c2"),
        ("score_results", "29ea67f0132744ff83317f2a6c5747b9b49674c0a7a90494c4549921eb9379b0"),
    ]:
        assert sha256(Path(name + ".json").read_bytes()).hexdigest() == digest
    s = data("score_rule")
    assert choose(s["folds"]) == s["rule"] and s["rule"]["choice"] == 10
    assert all(x["mismatch"] == [0, 0] for x in s["folds"])
    rows = data("score_results")
    previous = [t for p in "abc" for t in data("vtest_" + p)]
    n = data("shd_counts")["test"]["speakers"]
    assert [t["seed"] for t in rows] == list(SEEDS)
    print(
        "setup", sum(x["setup"] for x in s["folds"]), "search", sum(x["search"] for x in s["folds"])
    )
    print("projection cpu", median(x["feature"] for x in rows))
    for name, r in (("standard", 0.005), ("changed", 0.0005)):
        group = [o[name] for o in rows]
        print(
            r,
            "ridge, LDA, collect, edit",
            [median(x[k] for x in group) for k in ("ridge_cpu", "lda_cpu", "collect", "edit")],
        )
        for x, old in zip(group, previous, strict=True):
            assert x["seed"] == old["seed"] and x["r"] == r and 1 <= x["condition"] < 10
            if "packet" in x:
                t = torch.tensor(x["packet"], dtype=torch.double)
                assert t.numel() == 210
                p = torch.tensor(data("shd_counts")["train"]["classes"], dtype=torch.double) / 8156
                torch.testing.assert_close(edit(t).probabilities, p, atol=1e-12, rtol=1e-12)
            q = x["predictions"]
            assert (
                q["ridge"]["pred"] == old["original"]["pred"]
                if name == "standard"
                else q["lda"]["pred"] == old["selected"]["pred"]
            )
            for tag, v in q.items():
                assert v["correct"] == sum(v["speakers"])
                assert all(0 <= c <= d for c, d in zip(v["speakers"], n, strict=True))
                if tag != "ridge":
                    assert v["pred"] == q["lda"]["pred"] and not (
                        v["train_flips"] or v["test_flips"]
                    )
                if tag not in ("ridge", "selected"):
                    eps = 1e-8 if tag == "exact" else 3e-4
                    assert max(v["train_error"], v["test_error"]) < eps
        for key in ("ridge", "lda"):
            v = [x["predictions"][key] for x in group]
            print(
                key,
                mean(t["correct"] for t in v) / 2264,
                mean(sum(t["speakers"][4:6]) for t in v) / 1840,
            )
    assert sum(x["cross"]["test_flips"] for x in rows) == 436
    assert sum(x["cross"]["train_flips"] for x in rows) == 1281


if __name__ == "__main__":
    torch.set_num_threads(1)
    algebra()
    impossible()
    review()
