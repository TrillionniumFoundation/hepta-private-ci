"""Fresh, factorized synthetic benchmark. No previously held out arrays required."""
import json
import time
from pathlib import Path
from itertools import product
import numpy as np
from model import train, losses, utility, predict, ETA, PRICE, WIDTH
from terminal import decisions, entropy_costs


def source():
    a, b, c = np.array(list(product(range(4), repeat=3))).T
    amp = .4 + .15*c
    ids = np.stack([a, b, c, (a+b+c) % 8], axis=1)
    text = np.eye(8)[ids].reshape(64, 32)
    audio = amp[:, None]*np.sin(2*np.pi*((a[:, None]+1)*np.arange(32)/32 + b[:, None]/4))
    y, x = np.mgrid[-1:1:6j, -1:1:6j]
    frames = []
    for k in range(3):
        dx = x - ((a-1.5)/2 + .15*k*(c-1.5))[:, None, None]
        dy = y - ((b-1.5)/2)[:, None, None]
        frames.append((amp[:, None, None] * np.exp(-4*(dx**2 + dy**2))).reshape(64, 36))
    return [text, audio, frames[0], np.concatenate(frames, 1)]


def draw(tables, seed, n, excluded, stress):
    rng = np.random.default_rng(seed)
    ids = rng.integers(60, 64, n) if excluded else rng.integers(60, size=n)
    lo, hi, drop = (.06, .60, .25) if stress else (.03, .45, .15)
    targets = [v[ids] for v in tables]
    inputs = []
    for t in targets:
        e = rng.normal(size=t.shape)*rng.uniform(lo, hi, size=(n, 1))
        inputs.append((t+e)*(rng.random((n, 1)) > drop))
    return inputs, targets, ids


def measure(model, tables, i):
    inputs, _, ids = draw(tables, 764415+i, 1024, i%2, i>=2)
    stop = np.expm1(-ETA*(1-PRICE))/np.expm1(-ETA)
    p, paid = predict(inputs, model, ((0, 1, 3, 2), stop))
    start = time.monotonic()
    choices, results = decisions(p, model[1])
    results.update(seconds=time.monotonic()-start, features=float(np.mean(paid @ WIDTH)))
    model_risk = {name: entropy_costs(p, losses(outputs, model[1])) for name, outputs in choices.items()}
    for name, outputs in choices.items():
        delta = model_risk[name] - model_risk["joint"]
        if np.min(delta) < -1.1e-9:
            raise ArithmeticError("primal regret contradicts bound")
        score = losses(outputs, tables)
        decoded = score.argmin(-1)
        L = score.mean(1)[np.arange(len(ids)), ids]
        results[name] = dict(joint_count=int((decoded == ids[:, None]).all(1).sum()),
                             coherent=int((decoded == decoded[:, :1]).all(1).sum()),
                             risk=float(np.log(np.mean(np.exp(ETA*L)))/ETA),
                             average_conditional_excess=float(np.mean(delta)),
                             old_utility=float(np.mean(utility(score)[np.arange(len(ids)), ids])))
    return results


def run():
    tables = source()
    model = train(*draw(tables, 764414, 4096, False, False))
    return {name: measure(model, tables, i) for i, name in enumerate(
        ["seen", "excluded", "seen_stress", "excluded_stress"])}


if __name__ == "__main__":
    Path("result.json").write_text(json.dumps(run(), allow_nan=False))
