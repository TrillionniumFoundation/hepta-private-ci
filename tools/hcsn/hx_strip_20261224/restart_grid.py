"""Expand online smoothing, select only on validation, then compare on paired test blocks."""

import argparse
import json
from pathlib import Path
import time
import numpy as np
from scipy.special import logsumexp
import restart_online as m

GRID = (*range(-3, 14), None)
MODES = ("scalar", "order", "mixture")


def one(start, obs, n, offsets):
    a = start
    for h, (c, total, d) in enumerate(zip(obs, n, offsets, strict=True)):
        if d is not None:
            z = 2.0 ** max(-3, d + 2 - h)
            a = (c + z * a) / (total + z)
    return a


def select(prior, c, n):
    def scores(plan, h):
        return [
            m.bit(one(prior, c, n, ([d] * 8 if h is None else plan[:h] + [d] + plan[h + 1 :])))
            for d in GRID
        ]

    loss = scores(None, None)
    best = GRID[np.argmin(loss)]
    plan = [best] * 8
    trace = []
    for sweep in range(4):
        for h in (range(8) if sweep % 2 == 0 else reversed(range(8))):
            values = scores(plan, h)
            k = int(np.argmin(values))
            old = plan[h]
            if values[k] < values[GRID.index(old)]:
                plan[h] = GRID[k]
            trace.append([h, old, plan[h], values])
    return dict(scalar=[best] * 8, order=plan, mixture=None, loss=loss, trace=trace)


def experts(prior, c, n):
    return np.stack([one(prior, c, n, [d] * 8) for d in GRID])


def belief(obs, t):
    # Update at t uses only the probabilities of answers that have already been observed.
    z = np.log(obs).reshape(len(GRID), -1, t)
    prev = np.zeros_like(z)
    prev[:, :, 1:] = np.cumsum(z[:, :, :-1], axis=2)
    return np.exp(prev - logsumexp(prev, axis=0)).reshape(obs.shape)


def diagnostics(raw, forecast, t):
    individual = -np.log2(raw).reshape(len(GRID), -1, t).sum(2)
    loss = -np.log2(forecast).reshape(-1, t).sum(1)
    ideal = np.log2(len(GRID)) - logsumexp(-np.log(2) * individual, axis=0) / np.log(2)
    gap = loss - individual.min(0)
    err = float(abs(loss - ideal).max())
    assert err < 1.0e-8 and gap.min() > -1.0e-9 and gap.max() <= np.log2(len(GRID)) + 1.0e-9
    return dict(
        error=err,
        mean=float(gap.mean()),
        worst=float(gap.max()),
        bits=(individual.mean(1) / t).tolist(),
    )


def tune(q, b, t):
    selected = {}
    for k, v in m.features(q, b, t).items():
        trials = []
        for bias in m.BIAS:
            for gain in (m.GAIN if k != "constant" else [0.0]):
                w = m.policy(v, bias, gain)
                trials.append([m.bit(q * (1.0 - w) + w * b), bias, gain])
        selected[k] = min(trials, key=lambda row: row[0])
    return dict(choices=selected, bits=m.bit(b))


def validate(raw, v, part, t):
    x, y = m.cut(part, t)
    p = m.baseline(raw, x, v)[np.arange(y.size), y.ravel()]
    c, n = m.read_stats(m.counts(x, v)[0], y)
    sel = select(p, c, n)
    r = experts(p, c, n)
    mix = (r * belief(r, t)).sum(0)
    sel["bounds"] = diagnostics(r, mix, t)
    sel["fits"] = {
        name: tune(p, mix if name == "mixture" else one(p, c, n, sel[name]), t) for name in MODES
    }
    return sel


def predict(x, p, c, n, plan):
    # The full distribution is linear in the frozen row and in the eight observed count rows.
    # Accumulate only nine coefficients, sharing the count rows between experts.
    t = x.shape[1]
    if plan is None:
        past = np.roll(x, -1, axis=1)
        past[:, -1] = 0
        a, _ = m.read_stats(c, past)
        prob = belief(experts(p[np.arange(x.size), past.ravel()], a, n), t)
        iterator = zip(prob, ([d] * 8 for d in GRID), strict=True)
    else:
        iterator = [(np.ones(x.size), plan)]
    gains = np.zeros((9, x.size))
    for coefficient, offsets in iterator:
        w = coefficient
        for h in range(7, -1, -1):
            d = offsets[h]
            if d is None:
                continue
            lam = 2.0 ** max(-3, d + 2 - h)
            term = w / (n[h] + lam)
            gains[h + 1] += term
            w = term * lam
        gains[0] += w
    b = gains[0, :, None] * p
    for weight, data in zip(gains[1:], c, strict=True):
        b += weight[:, None] * data
    assert b.min() > 0 and abs(b.sum(1) - 1).max() < 1.0e-11
    return b


def contrast(a, b, t):
    d = (np.array(a) - np.array(b)) / t
    return dict(
        mean=float(d.mean()),
        se=float(d.std(ddof=1) / np.sqrt(len(d))),
        blocks=len(d),
        better=int((d < 0).sum()),
    )


def trial(key, raw, v, parts, original):
    t = original["t"]
    start = time.process_time()
    val = validate(raw, v, parts[1], t)
    elapsed = time.process_time() - start
    assert (
        np.max(abs(np.array(val["loss"][: len(m.GRID)]) - original["validation"]["values"]))
        < 1.0e-12
    )
    print(
        key,
        t,
        val["scalar"][0],
        val["order"],
        [fit["bits"] for fit in val["fits"].values()],
        flush=True,
    )
    x, y = m.cut(parts[2], t)
    p = m.baseline(raw, x, v)
    c, _ = m.counts(x, v)
    n = c.sum(-1, dtype=np.int64)
    rows = {}
    store = {}
    for mode in MODES:
        start = time.process_time()
        b = predict(x, p, c, n, val[mode])
        mix = m.mix_weights(x, p, b, val["fits"][mode])
        infer = time.process_time() - start
        scores, gap = m.evaluate(x, y, p, b, mix)
        assert scores["frozen"]["digest"] == original["results"]["frozen"]["digest"]
        for name, z in scores.items():
            store[mode + "." + name] = z.pop("by_block")
        rows[mode] = dict(scores=scores, posterior=gap, infer=infer)
        if mode == "mixture":
            a, _ = m.read_stats(c, y)
            iy = (np.arange(y.size), y.ravel())
            rows[mode]["offsets"] = diagnostics(experts(p[iy], a, n), b[iy], t)
        print(t, mode, {k: round(v["bpc"], 6) for k, v in scores.items()}, flush=True)
    tests = {}
    for mode in MODES:

        def diff(k, l):
            return contrast(store[mode + "." + k], store[mode + "." + l], t)

        tests[mode] = {
            k: diff("z", k) for k in ("frozen", "online", "ema", "zt", "hedge", "constant")
        }
        for name in ("online", "z", "hedge"):
            tests[mode][name + "_vs_previous"] = contrast(
                store[mode + "." + name], original["results"][name]["by_block"], t
            )
            tests[mode][name + "_vs_scalar"] = contrast(
                store[mode + "." + name], store["scalar." + name], t
            )
    return dict(t=t, n=len(x), validation=val, elapsed=elapsed, results=rows, contrasts=tests)


def run(root, key):
    m.torch.set_num_threads(1)
    ref = json.loads(Path(f"online_{key}.json").read_text())
    vocab, parts = m.load(root, key)
    raw, meta = m.fit(len(vocab), parts)
    assert meta["sha"] == ref["setup"]["sha"]
    return dict(
        key=key,
        sha=meta["sha"],
        cases=[trial(key, raw, len(vocab), parts, z) for z in ref["cases"]],
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("root")
    a.add_argument("key", choices=m.HOME)
    args = a.parse_args()
    doc = run(args.root, args.key)
    Path(f"grid_{args.key}.json").write_text(
        json.dumps(doc, allow_nan=False, separators=(",", ":")) + "\n"
    )
