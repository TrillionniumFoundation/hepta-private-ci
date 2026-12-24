"""Check statistical records, spectral scores, and their exact fully pooled limit."""

import json
from hashlib import sha256
from pathlib import Path
import random
from statistics import mean, median

import torch
from quadratic_readout import MIX, pack_class, unpack_class, scoring, factor, lower_cost_linear


def numerics():
    g = torch.Generator().manual_seed(593)
    p = 13
    X = torch.randn(47, p, dtype=torch.double, generator=g)
    records = [
        pack_class(torch.randn(n, p, dtype=X.dtype, generator=g) * s + s)
        for n, s in [(5, 0.75), (18, 2.0), (32, 0.4), (17, 1.9)]
    ]
    mus, covs = zip(*(unpack_class(a, p) for a in records))
    prior = X.new_tensor([a.n for a in records])
    prior /= prior.sum()
    pool = sum(w * c for w, c in zip(prior, covs, strict=True))
    observed = scoring(factor(records, p), X)

    def center(Z):
        return Z - Z[..., :1]

    for i, mix in enumerate(MIX):
        ref = []
        for m, c, w in zip(mus, covs, prior, strict=True):
            z = X - m
            V = (1 - mix) * c + mix * pool
            sign, ld = torch.linalg.slogdet(V)
            assert sign > 0
            ref.append(w.log() - 0.5 * (ld + (z * torch.linalg.solve(V, z.T).T).sum(-1)))
        torch.testing.assert_close(
            center(observed[:, i]), center(torch.stack(ref, dim=-1)), atol=1.0e-8, rtol=1.0e-11
        )
    U, b = lower_cost_linear(records, p)
    torch.testing.assert_close(
        center(observed[:, MIX.index(1.0)]), center(X @ U + b), atol=1.0e-8, rtol=1.0e-11
    )
    a = records[0]
    for bad in [
        a._replace(n=0),
        a._replace(values=a.values[:-1]),
        a._replace(values=a.values.float()),
        a._replace(values=torch.zeros_like(a.values)),
    ]:
        try:
            unpack_class(bad, p)
        except ValueError:
            continue
        raise AssertionError("accepted malformed triangle")


def inspect(name, expected):
    raw = Path("quadratic_" + name + ".json").read_bytes()
    assert sha256(raw).hexdigest() == expected
    d = json.loads(raw)
    r = json.loads(Path("retention_" + name + ".json").read_bytes())
    assert d["dataset"] == r["dataset"] and d["domain"] == name and d["device"] == "cpu"
    assert tuple(d["mixtures"]) == MIX == (0.5, 0.0, 0.9, 1.0)
    data = d["results"]
    assert d["feature"] > 0 and sum(r["n"][2]) == 10000 and sum(r["n"][1]) == 5000
    keys = []
    for seed in (11, 37, 83, 127, 211):
        plan = [(w, k, seed) for w in (40, 64) for k in ("affine", "tanh", "boundary")]
        random.Random(seed).shuffle(plan)
        keys.extend(plan)
    times = ["old", "new", "fit", "query", "linear_fit", "linear_query"]
    for (w, k, seed), row in zip(keys, data, strict=True):
        assert (w, k, seed) == (row["width"], row["kind"], row["seed"])
        p = w * 8
        assert row["storage"] == 5 * (4 + 2 * p + p * (p + 1))
        assert row["storage"] + 64 * w * 4 <= (547884 if w == 40 else 2146392)
        assert min(row[v] for v in times) > 0
        assert row["maximum"] < 0.001 and row["changed"] == 0
        assert row["linear"] == row["results"][MIX.index(1.0)] and len(row["results"]) == 4
        for rec in row["results"]:
            assert 0 <= rec["valid"] <= 5000 and len(bytes.fromhex(rec["hash"])) == 32
            assert all(0 <= a <= b for a, b in zip(rec["counts"], r["n"][2], strict=True))
    for w in (40, 64):
        for k in ("affine", "tanh", "boundary"):
            rows = [rec for rec in data if rec["width"] == w and rec["kind"] == k]
            print(name, w, k, "medians", *(round(median(x[v] for x in rows), 5) for v in times))
            for i, b in enumerate(MIX):
                R = [x["results"][i] for x in rows]
                print(
                    b,
                    "valid, old, new, combined",
                    round(mean(x["valid"] for x in R) / 50, 3),
                    *(
                        round(100 * mean(x["counts"][j] for x in R) / n, 3)
                        for j, n in enumerate(r["n"][2])
                    ),
                    round(mean(sum(x["counts"]) for x in R) / 100, 3)
                )


if __name__ == "__main__":
    torch.set_num_threads(1)
    numerics()
    for p, h in [
        ("quadratic_bench.py", "89eae4189d25be51c83a4832b9e6d56b9fece3d3f42554643336a1418a78290a"),
        (
            "quadratic_readout.py",
            "35920ac7f797c634a495d3b9a2ce9a2d35ad4264f1f04539adf6572d6e739762",
        ),
    ]:
        assert sha256(Path(p).read_bytes()).hexdigest() == h
    inspect("digits", "013b26f8ce04894ee652085efff525f5c233dd70fed734a7c757b017d6f24740")
    inspect("fashion", "c7ac13d99e3db0646c8660556df73e38def45b8463d029fda0dcf2c923a288c7")
