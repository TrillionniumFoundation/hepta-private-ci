"""Addressed retention with externally supplied write times. No text prediction."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from scipy.linalg import hadamard
from roll_phase import constants, array_step, critical

DELAYS = (1, 8, 64, 512, 4096)
GAINS = {"weak": 0.15, "critical": critical(), "strong": 9.0}
BASE = ("linear", "tanh", "gate")
DIGEST = {
    "TINY": "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed",
    "AUSTEN": "db9ada266958b1876bb95abedc2e9531813daafcb2ff9c6cf1218d1bfe856883",
}


def raw(key):
    data = Path(os.environ[key]).read_bytes()
    if sha256(data).hexdigest() != DIGEST[key]:
        raise ValueError("raw digest")
    if key == "AUSTEN":
        data = data.split(b"*** START OF THE PROJECT GUTENBERG EBOOK PRIDE AND PREJUDICE ***")[1]
        data = data.split(b"*** END OF THE PROJECT GUTENBERG EBOOK PRIDE AND PREJUDICE ***")[0]
    return np.frombuffer(data[9 * len(data) // 10 :], dtype=np.uint8)


def design():
    bits = np.unpackbits(np.arange(256, dtype=np.uint8)[:, None], axis=1).astype(float) * 2 - 1
    rotation = np.linalg.qr(np.random.default_rng(7026).normal(size=(8, 8)))[0]
    input = bits @ rotation
    anchors = np.packbits((hadamard(8) > 0).astype(np.uint8), axis=1).ravel()
    w = np.linalg.solve(input[anchors], 7 * bits[anchors])
    return bits, input @ w, anchors, w


def quality(pred, target, mask):
    z = (pred * target)[mask]
    return dict(
        count=len(z),
        bytes=int(((pred[mask] > 0) == (target[mask] > 0)).all(1).sum()),
        bits=int(((pred[mask] > 0) == (target[mask] > 0)).sum()),
        robust=int((z > 0.5).all(1).sum()),
        signed_min=float(z.min()),
        mean=float(z.mean()),
    )


def trial(indices, updates, current, masks, noise, seed, delays=DELAYS):
    bits, write, _, _ = design()
    rng = np.random.default_rng(seed)
    blank = np.zeros((*indices.shape, 8))
    q = constants()[-1]
    z = {a: (blank, blank + q, blank + q, blank) for a in GAINS}
    y = {a: blank for a in BASE}

    def step(values, enable):
        delta = rng.uniform(-noise, noise, blank.shape) if noise else 0.0
        d = write[values] * enable[..., None] + delta
        y["linear"] = 0.35 * y["linear"] + 0.65 * d
        y["tanh"] = np.tanh(d + 2 * y["tanh"])
        y["gate"] = np.where(enable[..., None], np.tanh(d), y["gate"])
        for key, g in GAINS.items():
            y[key], z[key] = array_step(d, z[key], gain=g)

    on = np.ones_like(indices, dtype=bool)
    for _ in range(4):
        step(indices, on)
    for val, gate in updates:
        for _ in range(4):
            step(val, gate)
    ans = {}
    for t in range(1, max(delays) + 1):
        step(indices, ~on)
        if t in delays:
            ans[str(t)] = {
                tag: {k: quality(v, bits[current], mask) for k, v in y.items()}
                for tag, mask in masks.items()
            }
    return ans


def all_words():
    bits, drive, a, w = design()
    test = np.setdiff1d(np.arange(256), a)
    return dict(
        anchors=a.tolist(),
        matrix=w.tolist(),
        error=float(abs(drive - 7 * bits).max()),
        critical=GAINS["critical"],
        runs={str(n): trial(test, [], test, {"held": test >= 0}, n, 8211) for n in (0.0, 0.25)},
    )


def corpus(key):
    rng = np.random.default_rng(1823)
    data = raw(key)
    offsets = rng.choice(len(data) - 12, 64, replace=False)
    index = np.arange(8)
    windows = data[offsets[:, None] + np.arange(12)]
    first = windows[:, :8].copy()
    current = first.copy()
    controls = np.argsort(rng.normal(size=(len(offsets), 8)), axis=1)[:, :4]
    updates = []
    covered = np.zeros_like(first, dtype=bool)
    for i in range(4):
        gate = controls[:, i, None] == index
        value = np.broadcast_to(windows[:, 8 + i, None], first.shape)
        updates.append((value, gate))
        current[gate] = value[gate]
        covered |= gate
    changed = covered & (first != current)
    masks = {"retained": ~covered, "updated": covered, "changed": changed}
    return dict(
        source=DIGEST[key],
        offsets=sha256(offsets.astype("<i8").tobytes()).hexdigest(),
        changed=int(changed.sum()),
        runs=trial(first, updates, current, masks, 0.25, 8526),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("trial", choices=["ALL", *DIGEST])
    args = p.parse_args()
    doc = all_words() if args.trial == "ALL" else corpus(args.trial)
    Path("roll_memory_" + args.trial.lower() + ".json").write_text(
        json.dumps(doc, allow_nan=False) + "\n"
    )
