"""Check all frozen speaker panels and temporal covariance against an independent Jacobian."""

from pathlib import Path
import json
import itertools
import numpy as np
import torch
import renewal_audio as m


def measured(r, case, tag):
    q = case[tag]
    who = np.asarray(q["speaker"])
    hit = np.asarray(q["hit"])
    n = m.REPS if tag == "events" else 1
    assert who.shape == (9, 12) and hit.shape == (n, 9)
    assert np.array_equal(who.sum(1), hit.sum(0))
    assert (who >= 0).all() and (who <= np.array(r["counts"]) * n).all()
    assert len(bytes.fromhex(q["pred"])) == 32
    mse = np.asarray(q["mse"])
    assert mse.shape == hit.shape and mse.min() > 0 and np.isfinite(mse).all()
    if r["split"] == "official":
        acc = hit.mean(0) / r["test"]
    else:
        size = np.array(r["counts"])
        ok = size > 0
        acc = (who[:, ok] / size[ok]).mean(1) / n
    return mse.mean(0), 100 * acc


def records():
    rows = []
    for i, seed in enumerate((11, 37, 83, 127, 211)):
        data = json.loads(Path(f"renewal_audio_{i}.json").read_text())
        expected = set(itertools.product(("fold", "official"), m.METHODS, m.BIASES))
        for r in data:
            expected.remove((r["split"], r["method"], r["bias"]))
            assert r["seed"] == seed and r["index"] == i
            assert r["fit"] > 0 and r["forward"] > 0
            assert len(r["loss"]) == (12 if r["method"] == "bp" else 0)
            for k in ("drive", "model", "held"):
                assert len(bytes.fromhex(r[k])) == 32
            assert len(r["counts"]) == 12 and sum(r["counts"]) == r["test"]
            if r["split"] == "official":
                assert (r["train"], r["test"]) == (8156, 2264)
            else:
                assert r["train"] + r["test"] == 8156
                assert sum(v > 0 for v in r["counts"]) == 2
            fixed = None
            for case, n in zip(r["cases"], m.POPS, strict=True):
                assert n == case["n"] and len(bytes.fromhex(case["model"])) == 32
                assert (
                    0 <= case["near"] <= 1
                    and case["trace"] > 0
                    and 0 < case["off"] < 1
                    and case["low"] >= -1.0e-9
                )
                assert min(case["clock"]) > 0 and len(case["clock"]) == 6
                assert case["clock"][4] > case["clock"][3]
                assert min(case["residual"]) > -1.0e-10 and case["residual"][5] == 0
                assert len(case["train"]) == len(case["theory"]) == len(case["residual"]) == 8
                assert min(case["train"] + case["theory"]) > 0
                measured(r, case, "events")
                x = measured(r, case, "continuous")
                if fixed is None:
                    fixed = x[1][:2]
                else:
                    assert np.array_equal(x[1][:2], fixed)
            rows.append(r)
        assert not expected
    assert sum(r["test"] for r in rows if r["split"] == "fold") == 4 * 8156
    for b in m.BIASES:
        for kind in m.METHODS:
            seen = sum(
                (np.array(r["counts"]) > 0).astype(int)
                for r in rows
                if r["split"] == "fold" and r["method"] == kind and r["bias"] == b
            )
            assert sorted(seen.tolist()) == [0, 0] + [1] * 10
    return rows


def stats(rows):
    for split, kind, bias in itertools.product(("official", "fold"), m.METHODS, m.BIASES):
        batch = [r for r in rows if (r["split"], r["method"], r["bias"]) == (split, kind, bias)]
        assert len(batch) == 5
        for j in range(3):
            paired = np.stack([measured(r, r["cases"][j], "events") for r in batch])
            mse, acc = paired.mean(0)
            print(
                split,
                kind,
                bias,
                m.POPS[j],
                "loss",
                mse.round(6).tolist(),
                "accuracy",
                acc.round(3).tolist(),
                "wins",
                int((paired[:, 0, 6] < paired[:, 0, 1]).sum()),
                int((paired[:, 1, 6] > paired[:, 1, 1]).sum()),
            )
    print("timing", np.median([a["clock"] for r in rows for a in r["cases"]], axis=0))


def simulation(u, n):
    # Differentiate the whole linear response to independent standardized innovations.
    d = u.shape[-1]

    def graph(z):
        b = a = torch.full_like(u[0], 0.5)
        out = []
        for v, r in zip(u, z, strict=True):
            s, f = m.charge(m.BIAS - v - m.g * b)
            H = a * f + r[0] * (a * f * (1 - f) / n).sqrt()
            L = (1 - a) / 2 + r[1] * ((1 - a) / (4 * n)).sqrt()
            b, a = 0.25 * b + s + m.c * H, a - H + L
            out.append(m.signal(b))
        return torch.cat(out)

    z = torch.zeros(len(u), 2, d, dtype=torch.double)
    J = torch.autograd.functional.jacobian(graph, z).flatten(1)
    return J @ J.T


def validate():
    torch.manual_seed(2023)
    u = 0.5 + 0.25 * torch.randn(4, 8, 3, dtype=torch.double)
    n = 256
    mean, noise, margin = m.moments(u, n)
    high = torch.stack([simulation(v, n) for v in u]).mean(0)
    err = float((noise - high).abs().max())
    print("independent covariance", err)
    assert err < 1.0e-8 and torch.linalg.eigvalsh(noise).min() > 0
    assert torch.equal(noise, noise.T)
    assert margin.shape == u.shape and mean.shape == (4, 24)
    Y = torch.eye(4, dtype=torch.double)
    prior = Y.mean(0)
    data = m.stats(mean, Y)
    w, b = m.solve(data, prior, noise)
    value = m.energy((w, b), data, prior, noise)
    alt = ((mean @ w + b - Y) ** 2).sum(1).mean() + torch.trace(w.T @ noise @ w)
    assert abs(value - float(alt)) < 1.0e-12
    x = m.Encoder(11, 0.25).double()
    assert sum(p.numel() for p in x.parameters()) == 6164
    a = torch.randn(4, 8, 70, dtype=torch.double)
    y = x.last_input(a)
    a[:, 4:] += 5
    assert torch.equal(y[:, :4], x.last_input(a)[:, :4])


if __name__ == "__main__":
    torch.set_num_threads(1)
    validate()
    stats(records())
