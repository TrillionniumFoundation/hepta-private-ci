"""Sparse conditional distribution edits. Alphabet size defaults to that of Tiny Shakespeare."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import process_time as cpu
import struct
import numpy as np
from restart_char_counts import count, data, contexts, ALPHABET, SCALES, WORDS

V = ALPHABET
LIMIT = 4 * WORDS
HEAD = struct.Struct("<4sB5I")
TAG = b"HXE1"
POLICIES = ("freq", "full", "whole_reg", "edit", "edit_reg")
PROXY = 16.0


def put(n):
    x = int(n)
    assert 0 <= x < 2**30
    row = bytearray()
    while x >= 128:
        row.append(128 | (x & 127))
        x >>= 7
    row.append(x)
    return bytes(row)


def get(buf, pos):
    x = 0
    for i in range(5):
        y = buf[pos]
        pos += 1
        x |= (y & 127) << (7 * i)
        if y < 128:
            assert x < 2**30 and (i == 0 or y != 0)
            return x, pos
    raise ValueError("bad integer")


def code_len(n):
    return (
        1
        + (n >= 128).astype(int)
        + (n >= 16384).astype(int)
        + (n >= 2097152).astype(int)
        + (n >= 268435456).astype(int)
    )


def full_rows(stats, alphabet=V):
    parent = np.zeros((1, alphabet))
    parent_keys = np.array([0])
    for h, (a, b) in enumerate(stats):
        keys, idx = np.unique(a // alphabet, return_inverse=True)
        n = np.zeros((len(keys), alphabet), np.int64)
        n[idx, a % alphabet] = b
        total = n.sum(1)
        if not h:
            prior = np.ones((1, alphabet)) / alphabet
            value = (n + 0.5) / (total[:, None] + 0.5 * alphabet)
        else:
            pk = keys % alphabet ** (h - 1)
            take = np.searchsorted(parent_keys, pk)
            assert np.array_equal(pk, parent_keys[take])
            prior = parent[take]
            value = (n + PROXY * prior) / (total[:, None] + PROXY)
        yield h, keys, n, total, prior, value
        parent = value
        parent_keys = keys


def choices(n, total, q, p):
    # Repeatedly split one positive-count item out of the remaining conditional.
    # Recompute both its mass and the total unedited mass for each candidate.
    m = total.size
    live = n > 0
    left = live.sum(1)
    cost = code_len(n) + 1
    sp = np.ones(m)
    sq = np.ones(m)
    val = p * np.log(p / q)
    keep = np.zeros(m)
    size = np.zeros(m, dtype=int)
    top = int(left.max())
    route = np.zeros((m, top), dtype=np.uint8)
    merit = np.zeros_like(route, dtype=float)
    charge = np.zeros_like(route, dtype=int)
    for k in range(top):
        r = np.nonzero(left > k)[0]
        remp = np.maximum(sp[r, None] - p[r], 1.0e-20)
        remq = np.maximum(sq[r, None] - q[r], 1.0e-20)
        score = val[r] + remp * np.log(remp / remq)
        score[~live[r]] = -np.inf
        best = score.argmax(1)
        route[r, k] = best
        live[r, best] = False
        size[r] += cost[r, best]
        sp[r] -= p[r, best]
        sq[r] -= q[r, best]
        keep[r] += val[r, best]
        charge[r, k] = size[r]
        merit[r, k] = (total[r] + PROXY) * (
            keep[r]
            + sp[r].clip(min=1.0e-20) * np.log(sp[r].clip(min=1.0e-20) / sq[r].clip(min=1.0e-20))
        )
    exact = (total + PROXY) * val.sum(1)
    assert np.max(np.abs(merit[np.arange(m), left - 1] - exact)) < 1.0e-6
    assert np.max(np.abs(size - (cost * n.astype(bool)).sum(1))) == 0
    return left, route, merit, charge


def hull(size, val):
    # Upper concave hull of discrete prefix choices, including not storing this row.
    stack = [(0, 0, 0.0)]
    for j, (x, y) in enumerate(zip(size, val, strict=True), 1):
        x = int(x)
        y = float(y)
        while len(stack) >= 2:
            _, a, b = stack[-2]
            _, c, d = stack[-1]
            if (d - b) * (x - c) > (y - d) * (c - a):
                break
            stack.pop()
        stack.append((j, x, y))
    return stack


def row_bytes(h, key, n, total, order):
    buf = bytearray(int(key).to_bytes(h, "little"))
    buf.append(len(order))
    buf.extend(put(total))
    for j in order:
        buf.append(j)
        buf.extend(put(n[j]))
    return bytes(buf)


def prepare(stats, alphabet=V):
    opts = []
    for h, keys, n, total, q, p in full_rows(stats, alphabet):
        if h < 2:
            opts.append((keys, n, total, None))
        else:
            left, route, merit, charge = choices(n, total, q, p)
            cost = charge + code_len(total[:, None]) + 1 + h
            opts.append((keys, n, total, (left, route, merit, cost)))
    return opts


def pack(opts, kind, scale, limit=LIMIT):
    chosen = []
    costs = HEAD.size
    todo = []
    for h, (keys, n, total, extra) in enumerate(opts):
        row = np.zeros(len(keys), int)
        chosen.append(row)
        if h < 2:
            for i, key in enumerate(keys):
                ids = np.nonzero(n[i])[0]
                costs += len(row_bytes(h, key, n[i], total[i], ids))
                row[i] = len(ids)
            continue
        left, route, merit, cost = extra
        for i, num in enumerate(left):
            count = int(total[i])
            k = int(num)
            tilt = count / (count + 8 * k) if kind.endswith("_reg") else 1.0
            if kind.startswith("edit"):
                rr = hull(cost[i, :k], merit[i, :k] * tilt)
                for (_, a, b), (kk, c, d) in zip(rr, rr[1:]):
                    todo.append((-(d - b) / (c - a), h, i, kk, c))
            else:
                t = int(cost[i, k - 1])
                gain = count if kind == "freq" else merit[i, k - 1] * tilt / t
                todo.append((-gain, h, i, k, t))
    assert costs <= limit
    # Respect per-row nesting, including when an earlier candidate did not fit.
    prev = [np.zeros_like(v) for v in chosen]
    for _, h, i, k, c in sorted(todo):
        add = c - prev[h][i]
        assert add > 0
        if costs + add <= limit:
            chosen[h][i] = k
            prev[h][i] = c
            costs += add
    lens = [np.count_nonzero(k) for k in chosen]
    raw = bytearray(HEAD.pack(TAG, scale, *lens))
    counts = []
    for h, (keys, n, total, extra) in enumerate(opts):
        edited = 0
        k = chosen[h]
        for i in np.nonzero(k)[0]:
            ids = np.nonzero(n[i])[0] if h < 2 else extra[1][i, : k[i]]
            edited += int(k[i] < (n[i] > 0).sum())
            raw.extend(row_bytes(h, keys[i], n[i], total[i], sorted(ids.tolist())))
        counts.append(dict(rows=int(lens[h]), symbols=int(k.sum()), partial=edited))
    assert len(raw) == costs <= limit
    return bytes(raw), counts


def decode(buf, alphabet=V):
    tag, selector, *rows = HEAD.unpack_from(buf, 0)
    assert tag == TAG and selector < len(SCALES)
    out = []
    pos = HEAD.size
    for h, m in enumerate(rows):
        keys = np.empty(m, np.int64)
        total = np.empty(m, np.int64)
        table = np.zeros((m, alphabet), np.int64)
        for r in range(m):
            keys[r] = int.from_bytes(buf[pos : pos + h], "little")
            pos += h
            k = buf[pos]
            pos += 1
            assert 0 < k <= alphabet and keys[r] < alphabet**h
            total[r], pos = get(buf, pos)
            prev = -1
            for _ in range(k):
                j = buf[pos]
                pos += 1
                assert prev < j < alphabet
                prev = j
                table[r, j], pos = get(buf, pos)
                assert table[r, j] > 0
        assert np.all(keys[1:] > keys[:-1]) and np.all(total >= table.sum(1))
        assert h > 1 or np.array_equal(total, table.sum(1))
        out.append((keys, table, total))
    assert pos == len(buf) and rows[0] == 1
    return out, SCALES[selector]


def project(q, n, total, lam):
    fixed = n > 0
    free = ~fixed
    before = (q * free).sum(1)
    count_left = total - n.sum(1)
    assert np.all((before > 0) | (count_left == 0))
    correction = count_left / np.where(before > 0, before, 1.0)
    return (lam * q + n + q * free * correction[:, None]) / (total[:, None] + lam)


def prepare_score(x, y, alphabet=V):
    # Use the unique short histories present at each test position, not a dense 65^4 table.
    plans = []
    prev = np.zeros(x.size, np.int64)
    for h, a in enumerate(contexts(x, alphabet)):
        valid = a.ravel() >= 0
        ix = np.nonzero(valid)[0]
        keys, first, inv = np.unique(a.ravel()[valid], return_index=True, return_inverse=True)
        parent = prev[ix[first]]
        assert np.array_equal(prev[ix], parent[inv])
        prev[ix] = inv
        final = ix if h == 4 else ix[(ix % x.shape[1]) == h - 1] if h else np.array([], int)
        plans.append((keys, parent, final, prev[final]))
    assert sum(len(a[2]) for a in plans) == x.size
    return plans, y


def compile_score(model, query):
    plans, y = query
    trees = []
    for (keys, n, total), (a, parent, final, read) in zip(model, plans, strict=True):
        _, i, j = np.intersect1d(keys, a, assume_unique=True, return_indices=True)
        trees.append((parent, j, n[i], total[i], final, read))
    return trees, y


def score(plan, lam, detail=False):
    levels, y = plan
    alphabet = levels[0][2].shape[1]
    p = np.ones((1, alphabet)) / alphabet
    out = np.empty(y.size)
    pred = np.empty(y.size, dtype=np.uint8)
    for h, (parent, j, n, total, final, read) in enumerate(levels):
        p = p[parent]
        p[j] = project(p[j], n, total, lam if h else 0.5 * alphabet)
        out[final] = p[read, y.ravel()[final]]
        if detail:
            assert np.all(np.abs(p.sum(1) - 1) < 1.0e-11) and np.all(p > 0)
            pred[final] = p.argmax(1)[read]
    ll = -np.log2(out).reshape(y.shape)
    if detail:
        return dict(
            bpc=float(ll.mean()),
            right=int((pred == y.ravel()).sum()),
            n=y.size,
            positions=ll.mean(0).tolist(),
            pred=sha256(pred.tobytes()).hexdigest(),
        )
    return float(ll.mean())


def run(file):
    (x, y), valid, test = data(file)
    clock = cpu()
    stats = count(x, y)
    prepare_data = cpu() - clock
    clock = cpu()
    options = prepare(stats)
    prepare_options = cpu() - clock
    clock = cpu()
    query = prepare_score(*valid)
    prepare_query = cpu() - clock
    results = {}
    tables = {}
    for kind in POLICIES:
        clock = cpu()
        raw, meta = pack(options, kind, 0)
        create = cpu() - clock
        clock = cpu()
        model, _ = decode(raw)
        prepare_v = compile_score(model, query)
        val = [score(prepare_v, lam) for lam in SCALES]
        chosen = int(np.argmin(val))
        raw = raw[:4] + bytes([chosen]) + raw[5:]
        tables[kind] = raw
        select = cpu() - clock
        results[kind] = dict(
            sha=sha256(raw).hexdigest(),
            size=len(raw),
            stats=meta,
            grid=val,
            scale=SCALES[chosen],
            fit=create,
            select=select,
        )
        print(kind, len(raw), create, select, SCALES[chosen], min(val), meta, flush=True)
    winner = min(results, key=lambda k: min(results[k]["grid"]))
    print("selected", winner, flush=True)
    clock = cpu()
    query = prepare_score(*test)
    plan_test = cpu() - clock
    for kind, raw in tables.items():
        clock = cpu()
        model, lam = decode(raw)
        summary = score(compile_score(model, query), lam, True)
        elapsed = cpu() - clock
        results[kind].update(test=summary, test_time=elapsed)
        print(kind, summary["bpc"], summary["right"], elapsed, flush=True)
    Path("char_sparse.pack").write_bytes(tables[winner])
    return dict(
        prepare_data=prepare_data,
        prepare_options=prepare_options,
        prepare_query=prepare_query,
        prepare_test=plan_test,
        winner=winner,
        results=results,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file")
    args = p.parse_args()
    Path("char_sparse.json").write_text(
        json.dumps(run(args.file), allow_nan=False, indent=2) + "\n"
    )
