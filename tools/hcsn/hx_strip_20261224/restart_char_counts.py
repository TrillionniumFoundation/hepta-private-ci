"""Exact, causal count updates under a stated word budget on the same fixed blocks."""

from pathlib import Path
from time import process_time as cpu
from hashlib import sha256
import json
import argparse
import numpy as np

ALPHABET = 65
WIDTH = 64
ORDERS = 4
WORDS = 31569
SCALES = (0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 128.0)
ROOT_HASH = "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"


def data(file):
    b = Path(file).read_bytes()
    assert sha256(b).hexdigest() == ROOT_HASH
    n = len(b)
    m, p = n * 8 // 10, n * 9 // 10
    keys = sorted(set(b[:m]))
    assert len(keys) == ALPHABET
    idx = {k: i for i, k in enumerate(keys)}

    def split(u):
        n = (len(u) - 1) // WIDTH
        v = np.fromiter((idx[c] for c in u), dtype=np.int64)
        return v[: n * WIDTH].reshape(n, WIDTH), v[1 : n * WIDTH + 1].reshape(n, WIDTH)

    return tuple(split(k) for k in (b[:m], b[m:p], b[p:]))


def contexts(x, alphabet=ALPHABET):
    yield np.zeros_like(x)
    prefix = np.zeros_like(x)
    for h in range(1, ORDERS + 1):
        prefix[:, h - 1 :] += x[:, : x.shape[1] - h + 1] * (alphabet ** (h - 1))
        z = prefix.copy()
        z[:, : h - 1] = -1
        yield z


def count(x, y, alphabet=ALPHABET):
    result = []
    for h, prefix in enumerate(contexts(x, alphabet)):
        allowed = prefix >= 0
        ids = prefix[allowed] * alphabet + y[allowed]
        keys, weights = np.unique(ids, return_counts=True)
        assert keys.max() < 2**63 and weights.max() < 2**31
        assert weights.sum() == len(x) * (WIDTH - max(h - 1, 0))
        result.append((keys, weights))
    return result


def budget(stats, limit):
    # Complete conditional rows. Two uint32s per nonzero and one offset per level.
    # The fixed format, scale and order metadata take 8 extra words in total.
    left = (limit - 8) // 2
    keep = []
    for j, (keys, w) in enumerate(stats):
        groups, start, counts = np.unique(keys // ALPHABET, return_index=True, return_counts=True)
        if j < 2:
            left -= len(keys)
        else:
            total = np.add.reduceat(w, start)
            keep.extend((int(-n), j, int(a), int(b)) for a, b, n in zip(start, counts, total))
    assert left >= 0
    mask = [np.full(len(k), j < 2) for j, (k, w) in enumerate(stats)]
    for _, j, a, b in sorted(keep):
        if b <= left:
            mask[j][a : a + b] = True
            left -= b
    return [(k[m], w[m]) for (k, w), m in zip(stats, mask, strict=True)]


def lookup(pair, history):
    keys, n = pair
    prefix, ix = np.unique(history.ravel(), return_inverse=True)
    table = np.zeros((len(prefix), ALPHABET))
    row = np.searchsorted(prefix, keys // ALPHABET)
    hit = (row < len(prefix)) & (prefix[row.clip(0, len(prefix) - 1)] == keys // ALPHABET)
    table[row[hit], keys[hit] % ALPHABET] = n[hit]
    return table[ix]


def prepared(stats, x):
    return [lookup(q, u) for q, u in zip(stats, contexts(x))]


def probabilities(counts, lam):
    a = counts[0]
    p = (a + 0.5) / (a.sum(1, keepdims=True) + 0.5 * ALPHABET)
    for c in counts[1:]:
        p = (c + lam * p) / (c.sum(1, keepdims=True) + lam)
    return p


def choose(stats, x, y):
    labels = y.reshape(-1)
    ix = np.arange(len(labels))
    levels = prepared(stats, x)
    scores = []
    for lam in SCALES:
        a = levels[0]
        p = (a[ix, labels] + 0.5) / (a[0].sum() + 0.5 * ALPHABET)
        for c in levels[1:]:
            p = (c[ix, labels] + lam * p) / (c.sum(1) + lam)
        scores.append(float(-np.log2(p).mean()))
    return scores


def score(stats, lam, x, y):
    p = probabilities(prepared(stats, x), lam)
    assert np.isfinite(p).all() and p.min() > 0 and np.abs(p.sum(-1) - 1.0).max() < 1e-11
    loss = -np.log2(p[np.arange(y.size), y.ravel()]).reshape(y.shape)
    pred = p.argmax(1).reshape(y.shape)
    return dict(
        bpc=float(loss.mean()),
        right=int((pred == y).sum()),
        n=y.size,
        positions=loss.mean(0).tolist(),
        pred=sha256(pred.astype("u1").tobytes()).hexdigest(),
    )


def packed(stats):
    # Count words, padding and offsets are included in storage.
    n = [len(z) for z, w in stats]
    head = np.array([len(n), *n, *([0] * (5 - len(n))), 0, 0], dtype="<u4")
    blocks = [np.stack((z, w), 1).astype("<u4").ravel() for z, w in stats]
    return np.concatenate([head, *blocks])


def unpacked(v):
    pos = 8
    rows = []
    for n in v[1 : 1 + int(v[0])]:
        n = int(n)
        z, w = v[pos : pos + 2 * n].reshape(n, 2).T.astype(np.int64)
        pos += 2 * n
        rows.append((z, w))
    assert pos == len(v)
    return rows


def trial(file):
    (a, b), (c, d), (x, y) = data(file)
    output = {}
    for name, h in [("one", 1), ("two", 2), ("three", 3), ("four", 4), ("bounded", 4)]:
        start = cpu()
        if h < 4:
            allrows = []
            for i, prefix in enumerate(contexts(a)):
                rows = prefix >= 0
                keys, n = np.unique(prefix[rows] * 65 + b[rows], return_counts=True)
                allrows.append((keys, n))
                if i == h:
                    break
        else:
            allrows = count(a, b)
        stats = budget(allrows, WORDS) if name == "bounded" else allrows
        payload = packed(stats)
        fit = cpu() - start
        start = cpu()
        val = choose(stats, c, d)
        j = int(np.argmin(val))
        payload[6] = j
        validated = cpu() - start
        start = cpu()
        test = score(unpacked(payload), SCALES[int(payload[6])], x, y)
        test_time = cpu() - start
        output[name] = dict(
            words=len(payload),
            pairs=[len(k) for k, w in stats],
            fit=fit,
            valid=validated,
            test_seconds=test_time,
            validation=val,
            best=j,
            test=test,
            sha=sha256(payload.tobytes()).hexdigest(),
        )
        print(
            name,
            len(payload),
            fit,
            validated,
            test_time,
            SCALES[j],
            val[j],
            test["bpc"],
            test["right"],
            flush=True,
        )
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    args = p.parse_args()
    Path("char_counts.json").write_text(
        json.dumps(trial(args.file), allow_nan=False, indent=2) + "\n"
    )
