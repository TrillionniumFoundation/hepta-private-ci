"""Match the decoder, warm start, regularization, label smoothing and data."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np
import torch

from factor import run
from language import text


def novel():
    raw = Path(os.environ["AUSTEN"]).read_bytes()
    key = "db9ada266958b1876bb95abedc2e9531813daafcb2ff9c6cf1218d1bfe856883"
    if hashlib.sha256(raw).hexdigest() != key:
        raise ValueError("unexpected Gutenberg 1342 snapshot")
    raw = raw.split(b"*** START OF THE PROJECT GUTENBERG EBOOK PRIDE AND PREJUDICE ***")[1]
    raw = raw.split(b"*** END OF THE PROJECT GUTENBERG EBOOK PRIDE AND PREJUDICE ***")[0]
    n = len(raw)
    parts = raw[: 8 * n // 10], raw[8 * n // 10 : 9 * n // 10], raw[9 * n // 10 :]
    vocab = {c: i for i, c in enumerate(sorted(set(parts[0])))}

    def chunk(r):
        return torch.tensor([vocab[v] for v in r]).unfold(0, 33, 32).contiguous()

    return [chunk(r) for r in parts], len(vocab)


def adam(steps):
    def train(prev, cur, out, bias, counts, n, prior):
        factors = [torch.tensor(a, requires_grad=True) for a in (prev, cur, out)]
        offset = torch.tensor(bias)
        mass = torch.tensor(0.98 * counts + 0.02 * n[..., None] * prior)
        opt = torch.optim.Adam(factors, lr=0.05)

        def loss():
            p, c, v = factors
            logits = (p[:, None, :] * c) @ v.T + offset
            return -(mass * logits.log_softmax(-1)).sum() + 0.5 * sum(t.square().sum() for t in factors)

        path = []
        for _ in range(steps):
            opt.zero_grad(set_to_none=True)
            obj = loss()
            path.append(float(obj.detach()))
            obj.backward()
            opt.step()
        with torch.no_grad():
            path.append(float(loss()))
        return *(p.detach().numpy() for p in factors), path

    return train


def counts_score(corpus):
    (train, _, test), k = corpus()
    tic = time.process_time()

    def keys(rows):
        cur = rows[:, :-1]
        lag = np.pad(cur[:, :-1], ((0, 0), (1, 0)), constant_values=k)
        return lag, cur, rows[:, 1:]

    a, b, c = keys(train.numpy())
    n = np.bincount(((a * k + b) * k + c).flatten(), minlength=(k + 1) * k * k).reshape(k + 1, k, k)
    p = n.sum(0) + 1.0
    p /= p.sum(1, keepdims=True)
    q = (n + 32 * p) / (n.sum(2, keepdims=True) + 32)
    a, b, c = keys(test.numpy())
    return dict(
        bigram=float(-np.log2(p[b, c]).mean()),
        trigram=float(-np.log2(q[a, b, c]).mean()),
        blocks=[len(train), len(test)],
        vocabulary=k,
        full_entries=q.size,
        cpu=time.process_time() - tic,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=["tiny", "novel"])
    args = ap.parse_args()
    corpus = novel if args.dataset == "novel" else text
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    warm = torch.ones(1, requires_grad=True)
    warm.sum().backward()
    torch.optim.Adam([warm]).step()
    result = dict(dataset=args.dataset, counts=counts_score(corpus))
    for name, kwargs in [
        ("mm128", dict(mm_steps=128)),
        ("adam128", dict(optimizer=adam(128))),
        ("adam512", dict(optimizer=adam(512))),
    ]:
        r = run(data=corpus, **kwargs)
        path = r.pop("objective")
        r.update(first=path[0], last=path[-1], increases=int((np.diff(path) > 1e-7).sum()))
        result[name] = r
    initials = [result[n]["first"] for n in ("mm128", "adam128", "adam512")]
    if max(initials) - min(initials) > 1e-6:
        raise ArithmeticError("initial objective mismatch")
    print(json.dumps(result, indent=2, allow_nan=False))
