"""Independent mixture identity, exact recovery regime and archive checks."""

from pathlib import Path
import json
import numpy as np
import torch
import nominal_cov as c
from check_nominal_pilot import resample
from check_nominal_shift import reports as earlier


def check():
    torch.manual_seed(813)
    y = torch.arange(20).repeat(5)
    basis = torch.randn(20, 20, dtype=torch.double)
    basis += torch.eye(20) * 10
    model, meta = c.train(basis[y], y)
    assert meta["mean_noise"] < 1e-24
    for labels in (torch.arange(32) % 7, torch.arange(32) % 3, torch.arange(32) % 20):
        p = torch.bincount(labels, minlength=20).double() / 32
        shifted = basis[labels] + torch.randn(20, dtype=torch.double) * 23
        est, _ = c.estimate(model, shifted)
        assert (est["variance"] - p).abs().max() < 1e-7
    # Distinct two-category mixtures with the same covariance.
    a = torch.tensor([0.125, 0.875] + [0.0] * 18, dtype=torch.double)
    b = a.flip(0).roll(2)
    assert not torch.equal(a, b) and torch.allclose(
        torch.diag(a) - a[:, None] * a, torch.diag(b) - b[:, None] * b
    )
    assert torch.allclose(c.invert(a * (1 - a)), (a + b) / 2)
    assert torch.allclose(c.invert(a * 0), torch.ones_like(a) / 20)
    t = torch.rand((17, 20), dtype=torch.double)
    calc = (t - t.mean(0)).square().mean(0)
    assert torch.allclose(calc, (t[:, None] - t).square().mean((0, 1)) / 2)


def validate(split):
    docs = [json.loads(Path(f"nominal_cov_{split}_{i}.json").read_text()) for i in range(5)]
    old = earlier(split)
    count = []
    errors = []
    for i, (a, b) in enumerate(zip(docs, old)):
        assert (a["split"], a["index"]) == (split, i)
        assert tuple(a["models"]) == c.sh.KEYS
        for k, v in a["models"].items():
            meta = v["meta"]
            assert meta["residual"] < 1e-8 and 1 <= meta["condition"] < 1e6
            assert meta["cost"] > 0 and meta["max_noise"] >= meta["mean_noise"] > 0
            for r, s in zip(v["rows"], b["models"][k], strict=True):
                assert all(r[l] == s[l] for l in ("person", "count", "seed"))
                assert set(r["cases"]) == set(c.sh.SCENES)
                for scene, t in r["cases"].items():
                    assert tuple(t) == c.PATHS
                    for path, w in t.items():
                        ref = s["cases"][scene]["results"][path]["right"]
                        assert w["original"] == ref
                        errors.append(abs(ref - w["arms"]["base"]["right"]))
                        info = w["info"]
                        assert 0 <= info["negatives"] + info["large"] <= 20
                        assert info["cost"] >= info["inversion"] > 0
                        count.append(info["negatives"])
                        assert tuple(w["arms"]) == c.OPTIONS
                        for name, h in w["arms"].items():
                            assert 0 <= h["right"] <= r["count"] and 0 <= h["tv"] <= 1
                            if name == "known":
                                assert h["tv"] == 0
    print(split, "lower clipping", np.mean(count), "different hit counts", sum(errors))
    assert max(errors) == 0 and len(errors) == 1200
    for key in c.sh.KEYS:
        for path in c.PATHS:

            def cube(metric):
                return np.array(
                    [
                        [
                            [
                                [
                                    r["cases"][s][path]["arms"][m][metric]
                                    * (100 / r["count"] if metric == "right" else 1)
                                    for m in c.OPTIONS
                                ]
                                for s in c.sh.SCENES
                            ]
                            for r in a["models"][key]["rows"]
                        ]
                        for a in docs
                    ]
                )

            panel = cube("right")
            skew = panel[:, :, 1:].mean((1, 2))
            print(
                split,
                key,
                path,
                "equal",
                np.round(panel[:, :, 0].mean((0, 1)), 4),
                "skew",
                np.round(skew.mean(0), 4),
                "TV",
                np.round(cube("tv")[:, :, 1:].mean((0, 1, 2)), 4),
            )
            if split == "fold":
                print("variance minus base", np.round(resample(skew[:, 1] - skew[:, 0]), 4))


if __name__ == "__main__":
    check()
    for s in ("fold", "official"):
        validate(s)
