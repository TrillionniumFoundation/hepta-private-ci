"""Exhaustive bit-bucket moment checks and fixed-population summaries."""

from itertools import permutations
import numpy as np
from roll_switch import DIRECTIONS, read, router
from roll_bits import SEEDS, DIRECT, BP, DELAYED, bucket, sketches, codes, bit_loss, memberships
from roll_bits_null import CASES, START, END


def algebra():
    codeset = np.arange(1, 7)[np.array(list(permutations(range(6))))]
    x = ((codeset[..., None] >> np.array([2, 1, 0])) & 1) * 2.0 - 1
    t = np.eye(6)[[1, 4, 5, 2, 0, 3]]
    y = t @ x
    j = np.ones_like(t) / 6
    for i, h in enumerate((2, 4, 6), start=1):
        a, b = x[:, :, :i], y[:, :, :i]
        z = bucket(a, b, False)
        assert np.max(abs(z.mean(0) - j - (h - 1) / 5 * (t - j))) < 1e-13
        assert np.max(abs(bucket(a, b, True).mean(0) - t)) < 1e-13
        assert (z.sum(1) == 1).all() and (z.sum(2) == 1).all()
        rng = np.random.default_rng(407)
        s = rng.normal(size=(7, 6, 6))
        hit = memberships(a[:7], b[:7])
        direct = -np.log((router(s, 1, "set") * hit).sum(-1)).mean()
        assert abs(direct - bit_loss(s, hit)) < 1e-12
    bad = bucket(x[:, :, :1], np.broadcast_to(y[0:1, :, :1], (720, 6, 1)), True)
    assert abs(bad.mean(0) - j).max() < 1e-13
    # Enumerate all 64 target flips, each independently with probability .1.
    noise = (np.arange(64)[:, None] >> np.arange(6)) & 1
    prior = np.prod(np.where(noise, 0.1, 0.9), axis=1)
    assert np.max(abs(prior @ (1 - 2 * noise) - 0.8)) < 1e-13
    for seed in SEEDS:
        a = codes(np.broadcast_to(t, (168, 6, 6)), seed)
        r = sketches(a)
        assert np.allclose(r["three"], t)
        assert (
            np.max(
                abs(r["corrected"] - 1 / 6 - (5 / 6) * a[1][:, :, 0, None] * a[0][:, None, :, 0])
            )
            < 1e-13
        )


def summary():
    k = read("roll_keys_5")
    g = np.array(k["group"])
    a = np.array(k["actor"])[g > 1]
    records = []
    splits = []
    for i, seed in enumerate(SEEDS):
        r = read(f"roll_bits_{i}")
        assert r["seed"] == seed and 0 < r["flipped"] < 5040
        assert set(r["rows"]) == {*DIRECT, *BP}
        times = r["timing"]
        assert len(times["solves"]) == 5
        cost = sum(times["solves"]) + times["hessian"] + times["rhs"]
        assert 0 < cost < np.inf and 0 < times["design"] < np.inf
        splits.append((cost, times["design"]))
        records.append(r["rows"])
        for tag, v in r["rows"].items():
            assert len(bytes.fromhex(v["matrix"])) == 32 and 0 < v["seconds"] < np.inf
            loss = np.array(v["loss"])
            assert loss.shape == (5 if tag in DIRECT else 12, 6) and np.isfinite(loss).all()
            assert list(np.unravel_index(np.argmin(loss), loss.shape)) == v["selection"]
            if tag in DIRECT:
                assert max(v["residual"]) < 1e-8 and len(v["residual"]) == 5
            else:
                h = np.array(v["grad"])
                assert h.shape == (72, 2) and np.isfinite(h).all() and (h >= 0).all()
            assert v["labels"] == {"two": 2, "two_corrected": 2, "three": 3}.get(tag, 1)
            assert v["draws"] == (5 if tag in ("repeat", "flips") else 1)
            for name in ("wins", "ties", "fair"):
                x = np.array(v[name])
                assert x.shape == (2, 151) and x.min() >= 0 and x.max() <= 6 + 1e-12
            if tag == "three":
                assert max(v["identical_scores"], v["identical_weights"]) < 1e-8
    print("shared 8 direct variants / common feature", np.median(splits, axis=0))
    for name in (*DIRECT, *BP):
        h = [v[name] for v in records]
        p = np.mean([w["wins"] for w in h], axis=(0, 1)) * 100 / 6
        valid = np.mean([np.min(w["loss"]) for w in h])
        scores = [
            p.mean(),
            np.mean([p[a == i].mean() for i in np.unique(a)]),
            p[g[g > 1] == 3].mean(),
            valid,
            np.mean([w["nll"] for w in h]),
            np.median([w["seconds"] for w in h]),
        ]
        if name in BP:
            gradients = np.array([w["grad"] for w in h])[:, :, 1]
            scores.extend([np.median(gradients), np.max(gradients)])
        print(name, *(f"{v:.7g}" for v in scores))
    data = read("roll_bits_delay")
    assert set(data) == set(DELAYED)
    for name, v in data.items():
        for i, d in enumerate(DIRECTIONS):
            s = v[d]
            assert s["assignment"] == records[0][name]["wins"][i]
            for w in ("512", "4096"):
                assert (np.array(s["covered"]) <= s["strong_" + w]).all()
                assert (
                    np.array(s["strong_" + w])
                    == np.array(s["immediate"])
                    - s["strong_" + w + "_lost"]
                    + s["strong_" + w + "_rescued"]
                ).all()
        print(
            name,
            *(
                sum(sum(r[z]) for r in v.values())
                for z in (
                    "assignment",
                    "covered",
                    "immediate",
                    "strong_4096",
                    "strong_4096_bits",
                    "tanh_4096",
                    "gate_4096",
                )
            ),
        )
    near = read("roll_bits_near")
    for item, w in zip(near, records, strict=True):
        assert item["near"] == 1812 and item["max_gap"] <= 1e-6
        assert item["hits"] == np.sum(w["end64"]["wins"])
        assert abs(item["truth"] - 1 / 6) < 1e-7
    null = read("roll_bits_null")
    assert len(null) == END - START == 256
    for z in null:
        assert set(z) == set(CASES) and z["fixed"]["choice"] == [2, 2]
        for v in z.values():
            assert 0 <= v["hits"] <= 1812 and 0 <= v["near"] <= 1812
            assert all(0 <= v[k] <= 1 + 1e-12 for k in ("truth", "fair", "delta", "max_gap"))
    for tag in CASES:
        hit = np.array([v[tag]["hits"] for v in null]) * 100 / 1812
        print(
            tag,
            hit.mean(),
            np.quantile(hit, [0, 0.025, 0.5, 0.975, 1]),
            np.mean([v[tag]["truth"] for v in null]),
        )


if __name__ == "__main__":
    algebra()
    summary()
