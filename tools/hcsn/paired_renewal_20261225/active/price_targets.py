"""Construct teacher labels only on the support and send two physical prices or two scalars."""

import hashlib
import math
import sys
from pathlib import Path
from time import perf_counter as now

import torch
from torch.nn import functional as F

from abandonment import transmit
from acoustic_cv import encode
from acoustic_model import project, readout, transform
from amount_pair import encode_amount
from hear_search import load
from match_speaker import ridge
from price_intervals import enclose
from speaker_edits import SEEDS, partitions

ROOT2 = math.sqrt(2.0)
BITS = [12, 16, 20]


def digest(x):
    return hashlib.sha256(x.contiguous().numpy().tobytes()).hexdigest()


def equal(x):
    a, b = x.chunk(2, -1)
    return torch.cat([a + b, a - b], -1) / ROOT2


def physical(a, d, bits):
    clock = now()
    v = encode_amount(0.18 - 0.14 * a, 0.09 + 0.007 * d, 8)
    b, _ = transmit(v[:, None])
    cost = now() - clock
    factor = 2**bits
    words = ((b - 1) * factor).round().long()
    if not bool(((words >= 0) & (words < factor)).all()):
        raise ValueError("price bits")
    send = now() - clock
    at = now()
    xmin, xmax, ql, qr, sil = enclose(1 + words.double() / factor, bits, 8)
    low = torch.cat([(0.18 - xmax[:, 0]) / 0.14, (ql[:, 0] - 0.09) / 0.007], -1)
    high = torch.cat([(0.18 - xmin[:, 0]) / 0.14, (qr[:, 0] - 0.09) / 0.007], -1)
    start = torch.tensor([0.0] * 10 + [-1.0] * 10, dtype=torch.float64)
    lo = torch.maximum(low, start) / ROOT2
    hi = high.clamp_max(1.0) / ROOT2
    return (
        lo,
        hi,
        dict(
            encode=send,
            pricing=cost,
            decode=now() - at,
            silent=int(sil.sum()),
            words=digest(words),
        ),
    )


def direct(a, d, bits):
    start = now()
    factor = 2**bits
    f = torch.stack((a, 0.5 + 0.5 * d), -1)
    words = torch.floor(f * factor).long().clamp(0, factor - 1)
    sent = now() - start
    at = now()

    def restore(z):
        u, v = (z.double() / factor).unbind(-1)
        return torch.cat([u, 2 * v - 1], -1) / ROOT2

    lo = restore(words)
    hi = restore(words + 1)
    return lo, hi, dict(encode=sent, decode=now() - at, words=digest(words))


@torch.no_grad()
def prepare(path):
    torch.set_num_threads(1)
    clock = now()
    (x, y, s), (v, w, t) = load(path, True)
    raw_train = x[s != 11]
    y_train = y[s != 11]
    keep = s == 11
    x, y, s = x[keep], y[keep], s[keep]
    for piece in raw_train.split(128):
        piece.copy_(encode(piece, "roll"))
    train = raw_train, y_train
    print("projection", flush=True)
    proj = project(*train)
    print("extract", flush=True)
    feature = transform(train[0], "hybrid", proj)
    del raw_train, train
    orig, w0 = readout(feature, y_train)
    hold = torch.randperm(
        len(feature), generator=torch.Generator().manual_seed(20261225)
    )[:160]
    prior = F.normalize(feature[hold] - orig).double()
    del feature
    print("teachers", flush=True)
    base_sec = now() - clock
    data = {}
    for k in [11, 4, 5]:
        raw, labels, index = (x, y, s) if k == 11 else (v, w, t)
        data[k] = (
            transform(encode(raw[index == k], "roll"), "hybrid", proj),
            labels[index == k],
        )
    targets = []
    rows = []
    for k, (f, label) in data.items():
        for seed in SEEDS:
            for shots, idx, q in partitions(label, seed):
                start = now()
                z = f[idx]
                h = F.normalize(z - z.mean(0))
                y1 = F.one_hot(label[idx], 20).float()
                teacher = ridge(h, y1, w0)
                prob = (10 * (h @ teacher).double()).softmax(-1)
                time = now() - start
                targets.append(equal(prob))
                rows.append(
                    dict(
                        seed=seed,
                        k=k,
                        shots=shots,
                        support=digest(idx),
                        teacher=time,
                        support_idx=idx,
                        query_idx=q,
                    )
                )
    target = torch.cat(targets)
    a, d = (ROOT2 * target).chunk(2, -1)
    coded = {}
    summary = {}
    for bits in BITS:
        for method in [physical, direct]:
            name = method.__name__ + str(bits)
            low, high, info = method(a, d, bits)
            valid = (low <= target) & (high >= target)
            assert valid.all(), (name, int((~valid).sum()))
            coded[name] = (low, high)
            summary[name] = dict(
                n=valid.numel(),
                width=(high - low).mean().item(),
                maximum=(high - low).max().item(),
                mean_a=(high - low)[:, :10].mean().item(),
                mean_d=(high - low)[:, 10:].mean().item(),
                max_error=((low + high) * 0.5 - target).abs().max().item(),
                **info,
            )
            print(name, summary[name], flush=True)
    setup = dict(
        sha=digest(target),
        old=digest(hold),
        rows=len(rows),
        n=len(target),
        base_sec=base_sec,
        transmission=summary,
    )
    features = {
        k: (F.normalize(f - orig).double(), labels) for k, (f, labels) in data.items()
    }
    return dict(
        setup=setup,
        features=features,
        prior=prior,
        w0=equal(w0.double()),
        rows=rows,
        target=target,
        coded=coded,
    )


if __name__ == "__main__":
    out = prepare(sys.argv[1])
    if len(sys.argv) > 2:
        with Path(sys.argv[2]).open("xb") as f:
            torch.save(out, f)
