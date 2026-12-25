"""Fixed trained byte conditionals, prefix-only fast writes, and bounded price gates."""

from pathlib import Path
import argparse
import hashlib
import json
import time
import numpy as np
import torch
from scipy.special import expit, logsumexp
import restart_native as price
import restart_sparse as table

HOME = {
    "tiny": (
        "shakespeare_bytes.txt",
        "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed",
    ),
    "austen": ("pg1342.txt", "db9ada266958b1876bb95abedc2e9531813daafcb2ff9c6cf1218d1bfe856883"),
}
GRID = (-3, -2, -1, 0, 1, 2, 3, 4, 5, 6)
BIAS = (-4.0, -2.0, -1.0, 0.0, 1.0, 2.0, 4.0)
GAIN = (-8.0, -4.0, -2.0, 0.0, 2.0, 4.0, 8.0)
HORIZON = 8


def digest(z):
    return hashlib.sha256(z).hexdigest()


def load(root, key):
    f, h = HOME[key]
    raw = (Path(root) / f).read_bytes()
    assert digest(raw) == h
    if key == "austen":
        book = b"THE PROJECT GUTENBERG EBOOK PRIDE AND PREJUDICE ***"
        raw = raw.split(b"*** START OF " + book)[1].split(b"*** END OF " + book)[0]
    n = len(raw)
    a, b = 8 * n // 10, 9 * n // 10
    vocab = bytes(sorted(set(raw[:a])))
    assert set(vocab) == set(raw) and len(vocab) == (65 if key == "tiny" else 97)
    lookup = np.zeros(256, np.int64)
    lookup[list(vocab)] = np.arange(len(vocab))
    v = lookup[np.frombuffer(raw, dtype=np.uint8)]
    return vocab, (v[:a], v[a:b], v[b:])


def cut(data, t):
    n = (len(data) - 1) // t
    return data[: n * t].reshape(n, t), data[1 : n * t + 1].reshape(n, t)


def fit(v, parts):
    start = time.process_time()
    x, y = cut(parts[0], 64)
    opt = table.prepare(table.count(x, y, v), v)
    raw, info = table.pack(opt, "edit", 0)
    model, _ = table.decode(raw, v)
    plan = table.compile_score(model, table.prepare_score(*cut(parts[1], 64), v))
    scores = [table.score(plan, z) for z in table.SCALES]
    i = int(np.argmin(scores))
    raw = raw[:4] + bytes([i]) + raw[5:]
    return raw, dict(
        sha=digest(raw),
        size=len(raw),
        fit=time.process_time() - start,
        scales=scores,
        scale=table.SCALES[i],
        selected=i,
        stats=info,
    )


def baseline(raw, x, v):
    model, lam = table.decode(raw, v)
    # Placeholder labels are never read; addresses come exclusively from observed x.
    plan, _ = table.compile_score(model, table.prepare_score(x, None, v))
    out = np.empty((x.size, v))
    p = np.ones((1, v)) / v
    for h, (parent, j, n, total, final, read) in enumerate(plan):
        p = p[parent]
        p[j] = table.project(p[j], n, total, lam if h else 0.5 * v)
        out[final] = p[read]
    return out


def counts(x, v, horizon=HORIZON):
    # A new run has no transitions. Write x_t against suffixes ending at t-1, then query.
    n, t = x.shape
    assert t < 65536
    out = np.zeros((horizon, n * t, v), dtype=np.uint16)
    sizes = []
    pairs = []
    for i, row in enumerate(x.tolist()):
        local = [{} for _ in range(horizon)]
        prev = []
        active = 0
        for j, a in enumerate(row):
            for order, key in enumerate(prev):
                hist = local[order]
                vec = hist.get(key)
                if vec is None:
                    vec = hist[key] = np.zeros(v, dtype=np.uint16)
                if not vec[a]:
                    active += 1
                vec[a] += 1
            prev = [a] + [v * key + a for key in prev[: horizon - 1]]
            for order, key in enumerate(prev):
                vec = local[order].get(key)
                if vec is not None:
                    out[order, i * t + j] = vec
        sizes.append(sum(len(h) for h in local))
        pairs.append(active)
    return out, dict(
        peak_rows=max(sizes),
        peak_pairs=max(pairs),
        rows=float(np.mean(sizes)),
        pairs=float(np.mean(pairs)),
        batch_bytes=out.nbytes,
        stream_one_hot=2 * v * max(sizes),
    )


def read_stats(stats, y):
    tot = stats.sum(-1, dtype=np.int64)
    at = stats[:, np.arange(y.size), y.ravel()]
    return at, tot


def adapt(base, entries, tot, offset):
    a = base
    for i, (c, m) in enumerate(zip(entries, tot, strict=True)):
        lam = 2.0 ** max(-3, offset + 2 - i)
        denom = m[:, None] if c.ndim == 2 else m
        a = (c + lam * a) / (denom + lam)
    return a


def features(base, online, t):
    # Only x_{t+1} can close the likelihood comparison of the two previous forecasts.
    delta = (np.log(online) - np.log(base)).reshape(-1, t)
    prior = np.zeros_like(delta)
    prior[:, 1:] = delta[:, :-1]
    x = torch.tensor(0.5 * prior, dtype=torch.double).unsqueeze(-1)

    def path(simple=False, rates=None, point=False):
        a = x.reshape(-1, 1, 1) if point else x
        return price.logflow(a, "z", simple=simple, rates=rates).numpy().reshape(-1, t)

    smooth = np.zeros_like(prior)
    for s in range(1, t):
        smooth[:, s] = 0.875 * smooth[:, s - 1] + 0.125 * prior[:, s]
    return dict(
        constant=np.zeros_like(delta),
        point=path(point=True),
        ema=np.tanh(smooth),
        z=path(),
        zt=path(True),
        strong=path(rates=x.new_tensor([1.16, 0.25, 0.875])),
    )


def policy(v, bias, gain):
    return expit(bias + gain * v).ravel()


def bit(v):
    return float(-np.log2(v).mean())


def tune(p, c, y):
    i = np.arange(y.size)
    prior = p[i, y.ravel()]
    n, tot = read_stats(c, y)
    history = [bit(adapt(prior, n, tot, z)) for z in GRID]
    offset = GRID[int(np.argmin(history))]
    b = adapt(prior, n, tot, offset)
    choices = {}
    for name, v in features(prior, b, y.shape[1]).items():
        trial = []
        for bias in BIAS:
            for gain in (GAIN if name != "constant" else (0.0,)):
                w = policy(v, bias, gain)
                trial.append([bit((1 - w) * prior + w * b), bias, gain])
        choices[name] = min(trial, key=lambda z: z[0])
    return dict(values=history, offset=offset, choices=choices, base=bit(prior))


def mix_weights(x, p, b, fit):
    # No scored label array is an input here. The dummy last column is dropped before all updates.
    n, t = x.shape
    past = np.roll(x, -1, axis=1)
    past[:, -1] = 0
    ix = (np.arange(x.size), past.ravel())
    q, r = p[ix], b[ix]
    features_now = features(q, r, t)
    odds = (np.log(r) - np.log(q)).reshape(n, t)

    # Fresh uniform prior at each independent block.
    def lag(a):
        v = np.zeros_like(a)
        v[:, 1:] = a[:, :-1].cumsum(1)
        return v

    weights = {
        "frozen": np.zeros_like(q),
        "online": np.ones_like(q),
        "posterior": expit(lag(odds)).ravel(),
    }
    for name, signal in features_now.items():
        _, bias, gain = fit["choices"][name]
        weights[name] = policy(signal, bias, gain)
    expert = np.stack(list(weights.values()))
    observed = np.log(q + expert * (r - q)).reshape(len(expert), n, t)
    cumulative = np.zeros_like(observed)
    cumulative[:, :, 1:] = observed[:, :, :-1].cumsum(2)
    prob = np.exp(cumulative - logsumexp(cumulative, axis=0))
    w = (expert * prob.reshape(expert.shape)).sum(0)
    weights["hedge"] = w.clip(0.0, 1.0)
    return weights


def forecast(raw, x, v, fit):
    p = baseline(raw, x, v)
    c, summary = counts(x, v)
    b = adapt(p, c, c.sum(-1, dtype=np.int64), fit["offset"])
    for a in (p, b):
        assert a.min() > 0 and abs(a.sum(1) - 1).max() < 1.0e-11
    return p, b, mix_weights(x, p, b, fit), summary


def evaluate(x, y, p, b, weights):
    n, t = x.shape
    assert np.array_equal(y[:, :-1], x[:, 1:])
    loss = {}
    scores = {}
    for name, w in weights.items():
        assert np.all((w >= 0) & (w <= 1))
        q = p * (1 - w[:, None]) + b * w[:, None]
        guess = q.argmax(1).astype(np.uint8).reshape(n, t)
        ll = -np.log2(q[np.arange(y.size), y.ravel()]).reshape(n, t)
        asset = ll.sum(1)
        loss[name] = asset
        scores[name] = dict(
            bpc=float(ll.mean()),
            n=y.size,
            right=int((guess == y).sum()),
            first=float(ll[:, :8].mean()),
            tail=float(ll[:, t // 2 :].mean()),
            digest=digest(guess.tobytes()),
            mix=float(w.mean()),
            sd=float(w.std()),
            by_block=asset.tolist(),
        )
    members = np.stack([v for k, v in loss.items() if k != "hedge"])
    gap = loss["hedge"] - members.min(0)
    ref = (np.log(len(members)) - logsumexp(-np.log(2) * members, axis=0)) / np.log(2)
    mismatch = float(abs(ref - loss["hedge"]).max())
    assert gap.max() <= np.log2(len(members)) + 1.0e-8 and gap.min() > -1.0e-8 and mismatch < 1.0e-8
    return scores, dict(
        arms=len(members), gap_max=float(gap.max()), gap_mean=float(gap.mean()), mismatch=mismatch
    )


def trial(raw, v, parts, t):
    a, b = cut(parts[1], t)
    start = time.process_time()
    p = baseline(raw, a, v)
    c, _ = counts(a, v)
    spec = tune(p, c, b)
    tuning = time.process_time() - start
    del c, p
    print("validated", t, spec, flush=True)
    del a, b
    x, y = cut(parts[2], t)
    start = time.process_time()
    p, b, w, info = forecast(raw, x, v, spec)
    infer = time.process_time() - start
    rows, gaps = evaluate(x, y, p, b, w)
    tests = []
    for cut_at in (1, 17, t // 2, t - 1):
        z = x[:4].copy()
        z[:, cut_at:] = (z[:, cut_at:] + 1) % v
        p2, b2, w2, _ = forecast(raw, z, v, spec)

        def error(aa, bb):
            return float(
                np.max(abs(aa.reshape(-1, t, v)[:4, :cut_at] - bb.reshape(4, t, v)[:, :cut_at]))
            )

        same = max(
            float(abs(aa.reshape(-1, t)[:4, :cut_at] - w2[k].reshape(4, t)[:, :cut_at]).max())
            for k, aa in w.items()
        )
        tests.append(max(error(p, p2), error(b, b2), same))
    assert max(tests) < 1.0e-12
    print(
        t,
        {k: (round(z["bpc"], 6), round(z["right"] / z["n"], 4)) for k, z in rows.items()},
        gaps,
        flush=True,
    )
    return dict(
        t=t,
        n=len(x),
        tune=tuning,
        forecast=infer,
        validation=spec,
        usage=info,
        results=rows,
        checks=tests,
        bounds=gaps,
    )


def run(root, key):
    torch.set_num_threads(1)
    v, parts = load(root, key)
    v = len(v)
    price.logflow(torch.zeros((2, 3, 1), dtype=torch.double))
    raw, setup = fit(v, parts)
    print(key, v, setup, flush=True)
    return dict(
        key=key,
        v=v,
        lengths=[len(q) for q in parts],
        setup=setup,
        cases=[trial(raw, v, parts, t) for t in (64, 1024)],
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("root")
    a.add_argument("key", choices=HOME)
    args = a.parse_args()
    doc = run(args.root, args.key)
    Path(f"online_{args.key}.json").write_text(
        json.dumps(doc, allow_nan=False, separators=(",", ":")) + "\n"
    )
