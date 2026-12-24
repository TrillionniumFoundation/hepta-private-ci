"""Negative controls: fit and validation can carry different amounts of correspondence information."""

import argparse
from hashlib import sha256
import numpy as np
import torch

import roll_bits as b
import roll_fisher as f
import roll_switch as sw
from roll_decision import save

START = 3200
END = 3456
CASES = ("bit", "unpaired", "no_labels", "fixed")


def sample(seed, truth):
    rng = np.random.default_rng(seed)
    assignments = rng.random((2, len(truth), 6)).argsort(-1)
    x, bad = np.where(assignments < 3, 1.0, -1.0)
    y = (truth @ x[..., None]).squeeze(-1)

    def sketch(t):
        return 5 * t[:168, :, None] * x[:168, None, :] / 6 + 1 / 6

    def signs(t):
        return x[168:, None, :] == t[168:, :, None]

    return sketch(y), sketch(bad), signs(y), signs(bad)


def assess(p, t):
    both = np.stack([p, p.swapaxes(-1, -2)])
    both_t = np.stack([t, t.swapaxes(-1, -2)])
    near = both >= both.max(-1, keepdims=True) - 1e-6
    gap = np.sort(both, axis=-1)
    return dict(
        hits=int((both.argmax(-1) == both_t.argmax(-1)).sum()),
        fair=float(((both_t * near).sum(-1) / near.sum(-1)).mean()),
        truth=float((both_t * both).sum(-1).mean()),
        delta=float(abs(both - 1 / 6).max()),
        max_gap=float((gap[..., -1] - gap[..., -2]).max()),
        near=int((near.sum(-1) > 1).sum()),
    )


def near():
    torch.use_deterministic_algorithms(True)
    a, t, g, u = b.material()
    z, v, sc, made = b.common(a)
    out = []
    for i, seed in enumerate(b.SEEDS):
        train = b.codes(t[:168], seed)
        valid = b.codes(t[168:192], seed + 5000)
        w, info = b.train_bp(z, v, train, valid, "end64", seed)
        raw = w.reshape(36, 32) / np.outer(*sc)
        old = sw.read(f"roll_bits_{i}")["rows"]["end64"]
        assert sha256(raw.tobytes()).hexdigest() == old["matrix"]
        assert info["loss"] == old["loss"] and info["grad"] == old["grad"]
        s = f.reapply([p[192:] for p in a], raw)
        p = sw.router(s, 1, "set")
        result = assess(p, t[192:])
        assert result["hits"] == np.sum(old["wins"])
        out.append(dict(score=float(abs(s).max()), seed=seed, **result))
    return out


def experiment(first, n):
    a, t, g, u = b.material()
    z, v, sc, made = b.common(a)
    h, _ = f.stats(z)
    lookup = list(zip(*(sample(seed, t[:192]) for seed in range(first, first + n))))
    x = np.concatenate([np.stack(v) for v in lookup[:2]])
    c = z.reshape(-1, z.shape[-1]).T @ x.reshape(len(x), -1).T / 168
    solves = [f.quadratic(h, c, float(h.trace() / len(h) * r))[0] for r in f.RIDGE]
    scores = [(v.reshape(-1, z.shape[-1]) @ w).T.reshape(len(x), 24, 6, 6) for w in solves]
    valid = np.stack(lookup[2])
    null = np.stack(lookup[3])
    results = []
    for i in range(n):
        losses = {k: [] for k in CASES[:-1]}
        for ss in scores:
            s = np.stack([ss[i], ss[n + i]])
            panels = np.asarray(f.MULT)[:, None, None, None, None] * s
            marginal = sw.router(panels, 1.0, "set")
            for name, xidx, target in (
                ("bit", 0, valid),
                ("unpaired", 1, valid),
                ("no_labels", 1, null),
            ):
                mass = (marginal[:, xidx] * target[i]).sum(-1)
                if np.min(mass) < 1e-200:
                    row = b.validate(s[xidx], target[i])
                else:
                    row = (-np.log(mass).mean((1, 2))).tolist()
                if i == 0:
                    assert np.max(abs(np.array(row) - b.validate(s[xidx], target[i]))) < 1e-8
                losses[name].append(row)
        choices = {}
        for k in CASES:
            if k == "fixed":
                r, j = 2, 2
            else:
                r, j = map(int, np.unravel_index(np.argmin(losses[k]), (len(f.RIDGE), len(f.MULT))))
            weights = solves[r][:, i if k == "bit" else n + i] * f.MULT[j]
            w = weights.reshape(36, 32) / np.outer(*sc)
            s = f.reapply([p[192:] for p in a], w)
            p = sw.router(s, 1, "set")
            choices[k] = dict(choice=[r, j], **assess(p, t[192:]))
        results.append(choices)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("near", "null"))
    args = p.parse_args()
    torch.set_num_threads(1)
    if args.mode == "near":
        data = near()
        print(data)
    else:
        data = []
        for start in range(START, END, 64):
            data.extend(experiment(start, 64))
            print(len(data), flush=True)
        for k in CASES:
            acc = np.array([v[k]["hits"] for v in data]) / 1812 * 100
            print(k, np.mean(acc), np.quantile(acc, [0, 0.025, 0.5, 0.975, 1]))
    save("bits_" + args.mode, data)
