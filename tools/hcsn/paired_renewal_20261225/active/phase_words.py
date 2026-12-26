"""Consecutive-token indicators from two successive, actually priced three-age windows."""

import math
from collections import Counter, defaultdict
import torch
import numpy as np
from scipy import sparse
from abandonment import transmit, velocity, quotes_to_coordinates
from quotes import Q0

RHO = 0.85


@torch.no_grad()
def lookup():
    lo, hi = (
        torch.tensor(-1.25, dtype=torch.float64),
        torch.tensor(0.0, dtype=torch.float64),
    )
    q = hi.new_tensor(Q0)
    for _ in range(54):
        mid = (lo + hi) / 2
        if velocity(mid, q) < 0.25:
            lo = mid
        else:
            hi = mid
    indicator = torch.tensor([[0, 0], [0, 1], [1, 0], [1, 1]], dtype=torch.float64)
    read = -1.25 + (1.25 + hi) * indicator
    v = velocity(read, torch.full_like(read, Q0))
    assert float((v - 0.25 * indicator).abs().max()) < 1e-13
    words, _ = transmit(v[..., None].expand(-1, -1, 2), rho=RHO)
    y = quotes_to_coordinates(words)
    j = y[:, 1] - 0.5 * y[:, 0] + 0.5
    single = 2 * j.sum(1)
    both = 0.75 * (single - math.pi * (j[:, 0] - j[:, 1]) / RHO)
    actual = torch.stack([single, both], -1)
    ref = torch.stack([indicator[:, 1], indicator.prod(1)], -1)
    err = float((actual - ref).abs().max())
    if err > 1e-10 or not torch.equal(actual.round(), ref):
        raise ArithmeticError("code")
    return actual.round().long().tolist(), dict(
        rho=RHO,
        read=float(hi),
        speed=v.tolist(),
        prices=words.tolist(),
        raw=actual.tolist(),
        max_error=err,
    )


def features(train, tests, book, kind):
    """Skip a code only when its two possible inactive outputs have already been checked."""
    if kind not in ("single", "directed", "unordered"):
        raise ValueError(kind)
    terms = {(w,) for seq in train for w in seq}
    if kind != "single":
        terms.update({(a, b) for seq in train for a, b in zip(seq, seq[1:])})
    words = {}
    by_last = defaultdict(list)
    for v in sorted(terms):
        feat = v if kind != "unordered" else tuple(sorted(v))
        index = words.setdefault(feat, len(words))
        by_last[v[-1]].append((v, index))
    if kind == "unordered":
        for a, b in [t for t in terms if len(t) == 2 and t[0] != t[1]]:
            if (b, a) not in terms:
                by_last[a].append(((b, a), words[tuple(sorted((a, b)))]))

    def build(prompts):
        indices = []
        values = []
        row = [0]
        work = 0
        for seq in prompts:
            counts = Counter()
            prev = None
            for w in seq:
                for term, i in by_last[w]:
                    work += 1
                    match = prev == term[0] if len(term) == 2 else False
                    val = book[2 * int(match) + 1][len(term) - 1]
                    if val:
                        counts[i] += val
                prev = w
            order = 1 if kind == "single" else 2
            check = Counter()
            for n in range(1, order + 1):
                for j in range(len(seq) - n + 1):
                    key = seq[j : j + n]
                    if kind == "unordered":
                        key = tuple(sorted(key))
                    if key in words:
                        check[words[key]] += 1
            assert counts == check
            indices += list(counts.keys())
            values += list(counts.values())
            row.append(len(values))
        return sparse.csr_matrix(
            (np.array(values, dtype=np.float64), indices, row),
            shape=(len(prompts), len(words)),
        ), work

    x, train_work = build(train)
    z, test_work = build(tests)
    idf = 1 + np.log((1 + x.shape[0]) / (1 + x.getnnz(axis=0)))

    def norm(a):
        b = a.multiply(idf)
        scale = np.sqrt(np.asarray(b.multiply(b).sum(axis=1))).clip(1e-15)
        return b.multiply(1 / scale).tocsr()

    return (
        norm(x),
        norm(z),
        dict(
            train_windows=train_work,
            test_windows=test_work,
            columns=len(words),
            train_nonzero=x.nnz,
            test_nonzero=z.nnz,
        ),
    )
