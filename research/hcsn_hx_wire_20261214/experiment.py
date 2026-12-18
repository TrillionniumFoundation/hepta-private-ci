"""Fixed-budget encoder benchmark. See PROTOCOL.md. No raw waveforms required."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
from time import perf_counter

import numpy as np
from scipy.special import softmax, logsumexp

import flow
import baselines

SEEDS = (13, 41, 97, 211, 373)
MODELS = (*flow.KINDS, "tanh", "lif", "transformer", "wide")
PANELS = dict(cal="a9076ed42c7fddd3726249a5ae06badfb8d566f437cac0c6555333b90a81aae6",
              dev="92b21f06f0eae6024b06968c8d24ed138eef80eedd1da25b894cba84965a9b02",
              test="ba83a9c2ecf5f29460231d517e05166aa28d32473fc71f6c702ee3375b454bc7")


def load_data(name, audio="../audio"):
    if name == "audio":
        parts, seen = [], set()
        for split, digest in PANELS.items():
            path = Path(audio)/f"new_{split}.npz"
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unexpected checksum for {path}")
            with np.load(path, allow_pickle=False) as d:
                if set(d["speaker"]) & seen:
                    raise ValueError("overlapping speakers")
                seen.update(d["speaker"])
                parts.append((d["x"].astype(float), d["y"], d["speaker"]))
    elif name == "digits":
        from sklearn.datasets import load_digits
        d = load_digits()
        parts = [(d.images[s], d.target[s], None)
                 for s in (slice(1078), slice(1078, 1437), slice(1437, 1797))]
    else:
        raise ValueError(name)
    train = parts[0][0]
    mu, scale = train.mean((0, 1)), train.std((0, 1)) + 1e-6
    return [((x-mu)/scale, y, speaker) for x, y, speaker in parts]


def ce(logits, y):
    return float(np.mean(logsumexp(logits, axis=1) - logits[np.arange(len(y)), y]))


def metrics(logits, y, groups):
    ok = logits.argmax(1) == y
    m = dict(acc=float(ok.mean()), ce=ce(logits, y),
             correct=np.packbits(ok).tobytes().hex(), n=len(ok))
    if groups is not None:
        m["speaker"] = {s: float(ok[groups == s].mean()) for s in np.unique(groups)}
    return m


def adam(p, grad, mom, vel, step, lr=.005):
    for k, g in grad.items():
        mom[k] *= .9
        mom[k] += .1*g
        vel[k] *= .999
        vel[k] += .001*g*g
        p[k] -= (lr/(1-.9**step))*mom[k]/(np.sqrt(vel[k]/(1-.999**step))+1e-8)


def single(name, data, kind, seed, epochs=30, width=16):
    (train, y, _), (dev, yd, gd), (test, yt, gt) = data
    backend = flow if kind in flow.KINDS else baselines
    start = perf_counter()
    p = backend.init(kind, train.shape[-1], width, 10, np.random.default_rng(seed))
    rng = np.random.default_rng(1000+seed)
    initial = {k: v.copy() for k, v in p.items()}
    mom, vel = [{k: np.zeros_like(v) for k, v in p.items()} for _ in range(2)]
    step = 0
    trace = []
    best = np.inf
    chosen = epochs
    selected = None
    for epoch in range(1, epochs+1):
        idx = rng.permutation(len(y))
        loss = 0.
        for block in range(0, len(y), 48):
            sel = idx[block:block+48]
            batch = train[sel]
            logits = backend.run(kind, p, batch)[0]
            loss += len(sel)*ce(logits, y[sel])
            dy = softmax(logits, axis=1)
            dy[np.arange(len(sel)), y[sel]] -= 1
            grad = backend.run(kind, p, batch, dy/len(sel))[2]
            step += 1
            adam(p, grad, mom, vel, step)
        epoch_log = dict(train_ce=loss/len(y))
        if name == "digits":
            v = backend.run(kind, p, dev)[0]
            val = ce(v, yd)
            epoch_log.update(val_ce=val, val_acc=float((v.argmax(1)==yd).mean()))
            if val < best:
                best, chosen = val, epoch
                selected = {k: x.copy() for k, x in p.items()}
        epoch_log["seconds"] = perf_counter()-start
        trace.append(epoch_log)
    if selected is not None:
        p = selected
    train_time = perf_counter()-start
    dev_logits = backend.run(kind, p, dev)[0]
    logits, _, _, stats = backend.run(kind, p, test)
    stats.pop("wire", None)
    seconds = perf_counter()-start
    result = dict(data=name, kind=kind, seed=seed, width=width, params=sum(v.size for v in p.values()),
                  selected_epoch=chosen, train_s=train_time, total_s=seconds, test=metrics(logits, yt, gt),
                  dev=metrics(dev_logits, yd, gd), diagnostics=stats,
                  shift={k: float(np.linalg.norm(v-initial[k])) for k, v in p.items()}, epochs=trace)
    if not np.isfinite(logits).all() or not all(np.isfinite(a).all() for a in p.values()):
        raise FloatingPointError(kind)
    damaged = []
    for j in range(test.shape[1]):
        x = test.copy()
        x[:, j] = 0
        pred = backend.run(kind, p, x)[0]
        damaged.append(float((pred.argmax(1)==yt).mean()))
    result["blank_one"] = damaged
    if kind in ("hx", "excitable"):
        full = flow.run(kind, p, test, kernel=flow.exact)[0]
        result["max_logit_lookup_error"] = float(np.max(abs(full-logits)))
        result["reference_disagreements"] = int((full.argmax(1) != logits.argmax(1)).sum())
    return result, p


def benchmark(args):
    out = Path(args.results)
    out.mkdir(exist_ok=True, parents=True)
    dat = load_data(args.dataset, args.audio)
    info = dict(platform=platform.platform(), numpy=np.__version__, python=platform.python_version(),
                threads=os.environ.get("OPENBLAS_NUM_THREADS"))
    for seed in args.seeds:
        for kind in np.random.default_rng(seed).permutation(args.models).tolist():
            ident = f"{args.dataset}_{seed}_{kind}"
            record, weights = single(args.dataset, dat, kind, seed)
            record["environment"] = info
            (out/(ident+".json")).write_text(json.dumps(record, allow_nan=False)+"\n")
            if args.checkpoints:
                dest = Path(args.checkpoints)
                dest.mkdir(parents=True, exist_ok=True)
                np.savez(dest/(ident+".npz"), **weights)
            print(ident, record["test"]["acc"], record["total_s"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", choices=("digits", "audio"))
    parser.add_argument("--audio", default="../audio")
    parser.add_argument("--results", default="results")
    parser.add_argument("--checkpoints", default="")
    parser.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    parser.add_argument("--models", nargs="+", default=MODELS, choices=MODELS)
    benchmark(parser.parse_args())
