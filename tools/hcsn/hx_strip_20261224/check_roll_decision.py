"""Independent checks for assignment math, matched controls and archived byte risk."""

import argparse
import numpy as np
import torch
import roll_decision as d
from roll_switch import read, router, DIRECTIONS, TEMPS, ROUTES


def math_checks():
    torch.manual_seed(214)
    x = torch.randn(2, 4, 4, dtype=torch.float64, requires_grad=True)
    assert torch.autograd.gradcheck(d.partition, (x,))
    assert torch.autograd.gradcheck(d.exact, (x,))
    v = torch.randn_like(x)
    p = d.exact(x)
    h = torch.autograd.grad((p * v).sum(), x)[0]
    assert (h * v).sum() > 0 and max(h.sum(-1).abs().max(), h.sum(-2).abs().max()) < 1e-12
    a = np.array([[1.0, 0.0], [0.0, 1.0]])
    for gap in (0, 0.5, 2, 8):
        x = torch.tensor(gap * a, requires_grad=True)
        e = d.exact(x).detach().numpy()[0, 0]
        b = np.exp(d.normalize(gap * a, 64))[0, 0]
        assert abs(e - 1 / (1 + np.exp(-2 * gap))) < 1e-13
        assert abs(b - 1 / (1 + np.exp(-gap))) < 1e-13
    rng = np.random.default_rng(1111)
    for factor in (0.0, 1.0, 10.0, 1000.0):
        x = factor * rng.normal(size=(2, 9, 6, 6))
        p = router(x, 1, "set")
        assert abs(p - d.exact(torch.tensor(x, requires_grad=True)).detach().numpy()).max() < 3e-11
        for k in d.ALPHAS:
            u = d.sharpen(p, k)
            assert (u.max(-1)[d.ratio_bound(p, k)] >= 0.65 - 1e-12).all()
    # Bit-majority can synthesize a byte outside the support.
    w = np.array([0.38, 0.32, 0.27, 0.01, 0.01, 0.01])
    b = np.array([1, 2, 4, 8, 16, 32], dtype=np.uint8)
    bits = np.unpackbits(b[:, None], axis=-1).astype(float) * 2 - 1
    assert np.packbits(w @ bits > 0).item() == 0
    assert np.packbits(d.sharpen(w, 64) @ bits > 0).item() == 1
    alt = np.unpackbits(np.arange(256, dtype=np.uint8)[:, None], axis=-1).astype(float) * 2 - 1
    loss = (bits[:, None, :] != alt[None, :, :]).sum(-1)
    cost = w @ loss
    assert cost.argmin() == 0 and (w @ (loss > 0)).argmin() == 1
    scale = read("roll_scale")
    for n in [4, 6, 8, 10, 12]:
        r = scale[str(n)]
        assert set(r["ms"]) == set(r["delta"])
        for k, t in r["ms"].items():
            assert len(t) == 7 and np.isfinite(t).all() and min(t) > 0
            assert 0 <= r["delta"][k] <= 1 + 1e-11
        print(n, {k: float(np.median(t)) for k, t in r["ms"].items()}, r["delta"])
    assert scale["6"]["delta"]["enum"] < 1e-12


def inspect(replay):
    g = np.array(read("roll_keys_5")["group"])
    g = g[g > 1]
    assert len(g) == 151
    short = read("roll_decision")
    long = read("roll_distant")
    early = read("roll_risk")
    gold = read("roll_longest")["selected"]
    routes = read("roll_router")
    if replay:
        p, t = d.selected()
        assert d.decision(p, t) == short
        assert d.decision(p, t, (64, 512, 4096), (1, 64)) == long
        assert d.many(p, t) == early
        assert d.evaluate_router() == routes
    assert set(short) == set(early) == set(map(str, d.ALPHAS)) and set(long) == {"1", "64"}
    for a, z in short.items():
        assert set(z) == set(DIRECTIONS)
        for name, y in z.items():
            if a in long:
                assert all(long[a][name][m] == v for m, v in y.items())
            if a == "1":
                for m, v in gold[name].items():
                    assert long[a][name][m] == v
            r = {k: np.asarray(t) for k, t in (long.get(a, z)[name]).items()}
            assert all(v.shape == (151,) and np.isfinite(v).all() for v in r.values())
            for k in (
                "assignment",
                "top_covered",
                "ratio_sufficient",
                "covered",
                "invalid_now",
                "strong_512",
            ):
                assert 0 <= min(r[k]) <= max(r[k]) <= 6
            assert y["assignment"] == gold[name]["assignment"]
            assert (r["top_covered"] >= r["ratio_sufficient"]).all()
            assert (r["top_covered"] + r["invalid_now"] <= 6).all()
            assert (r["covered"] <= r["assignment"]).all()
            assert (r["invalid_now"] + r["immediate"] <= 6).all()
            for n in (64, 512, 4096) if a in long else (64, 512):
                assert (r["top_covered"] <= r[f"top_{n}"]).all()
                assert (abs(r["assignment"] - r[f"strong_{n}"]) <= 6 - r["top_covered"]).all()
                assert (r[f"strong_{n}"] >= r["covered"]).all()
            s = {k: np.array(v) for k, v in early[a][name].items()}
            assert all(v.shape == (151,) and np.isfinite(v).all() for v in s.values())
            assert (s["bytes"] + s["invalid"] <= 384).all()
            assert (s["bytes"] * 8 <= s["bits"]).all() and (s["bits"] <= 7 * 384 + s["bytes"]).all()
            assert (
                s["posterior_bits"] <= np.array(early["1"][name]["posterior_bits"]) + 1e-9
            ).all()

        def normalized(z, key, scale):
            y = np.array([item[key] for item in z.values()]).sum()
            return round(100 * y / (2 * 151 * 6 * scale), 4)

        print(
            a,
            {
                k: normalized(long.get(a, z), k, 8 if k.endswith("_bits") else 1)
                for k in (
                    "assignment",
                    "covered",
                    "ratio_sufficient",
                    "top_covered",
                    "immediate",
                    "invalid_now",
                    "top_512",
                    "strong_512",
                    "strong_512_bits",
                    "strong_512_lost",
                    "strong_512_rescued",
                )
            },
        )
        print("64 draws", {k: normalized(early[a], k, 512 if k == "bits" else 64) for k in s})
        if a in long:
            print(
                "delayed",
                a,
                {
                    k: normalized(long[a], k, 8 if k.endswith("_bits") else 1)
                    for k in (
                        "strong_4096",
                        "strong_4096_bits",
                        "top_4096",
                        "tanh_4096",
                        "gate_4096",
                    )
                },
            )
    assert 0 <= routes["dp_error"] < 5e-11 and set(routes["steps"]) == set(map(str, d.STEPS))
    for k, r in routes["steps"].items():
        assert r["beta"] == TEMPS[np.argmin(r["loss"])] and len(r["loss"]) == len(TEMPS)
        for name in ("col", "matched_tv", "tv", "correct"):
            a = np.array(r[name])
            assert a.shape == (2, 151) and np.isfinite(a).all()
            assert 0 <= a.min() <= a.max() <= {"col": 5, "correct": 6}.get(name, 1) + 1e-10
        print(
            "steps",
            k,
            r["beta"],
            min(r["loss"]),
            np.mean(r["correct"]) * 100 / 6,
            np.max(r["col"]),
            np.mean(r["matched_tv"]),
            np.mean(r["tv"]),
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--math-only", action="store_true")
    ap.add_argument("--replay", action="store_true")
    args = ap.parse_args()
    math_checks()
    if not args.math_only:
        inspect(args.replay)
