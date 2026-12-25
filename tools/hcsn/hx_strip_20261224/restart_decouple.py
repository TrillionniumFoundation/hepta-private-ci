"""Matched-budget static table with the same 256-step training, evaluation and local writes."""

import argparse
import json
from pathlib import Path
from time import process_time
import numpy as np
from restart_char_counts import contexts
import restart_sparse as table
import restart_online as m
import restart_grid as g

SIZE = 29521 * 4
N = 108 * 1024
CLOCKS = (64, 256, 1024)


def split(a, t):
    x, y = m.cut(a, t)
    assert x.size >= N
    return x[: N // t], y[: N // t]


def count256(x, y):
    result = []
    for h, c in enumerate(contexts(x)):
        ok = c >= 0
        ids = c[ok] * 65 + y[ok]
        u, n = np.unique(ids, return_counts=True)
        assert n.sum() == len(x) * (x.shape[1] - max(h - 1, 0))
        result.append((u, n))
    return result


def fit(parts):
    x, y = m.cut(parts[0], 256)
    assert len(x) == 3485
    clock = process_time()
    stats = count256(x, y)
    counted = process_time() - clock
    opt = table.prepare(stats)
    prepared = process_time() - clock - counted
    candidate, meta = table.pack(opt, "edit", 0, limit=SIZE)
    packed = process_time() - clock - counted - prepared
    t0 = process_time()
    val = split(parts[1], 256)
    plan = table.compile_score(table.decode(candidate)[0], table.prepare_score(*val))
    curve = [table.score(plan, z) for z in table.SCALES]
    best = int(np.argmin(curve))
    model = candidate[:4] + bytes([best]) + candidate[5:]
    chosen = process_time() - t0
    return model, dict(
        meta=meta,
        sha=m.digest(model),
        clock=[counted, prepared, packed, chosen],
        scale=table.SCALES[best],
        curve=curve,
        size=len(model),
        train=x.size,
        train_sha=m.digest(x.astype("<i8").tobytes()),
    )


def evaluate(prob, y):
    ll = -np.log2(prob[np.arange(N), y.ravel()]).reshape(108, 1024)
    guess = prob.argmax(1).astype(np.uint8)
    return dict(
        bits=float(ll.mean()),
        blocks=ll.mean(1).tolist(),
        right=int((guess == y.ravel()).sum()),
        pred=m.digest(guess.tobytes()),
        n=y.size,
    )


def tune(raw, part):
    x, y = split(part, 1024)
    c, n = m.read_stats(m.counts(x, 65)[0], y)
    rows = {}
    for t in CLOCKS:
        z = x.reshape(-1, t)
        p = m.baseline(raw, z, 65)
        start = p[np.arange(y.size), y.ravel()]
        curve = [m.bit(b) for b in g.experts(start, c, n)]
        rows[t] = (curve, g.GRID[np.argmin(curve)])
    return rows


def run(root, save=False):
    _, parts = m.load(root, "tiny")
    start = process_time()
    raw, setup = fit(parts)
    plan = tune(raw, parts[1])
    setup["fit_tune"] = process_time() - start
    if save:
        Path("edit256.hxe").write_bytes(raw)
    x, y = split(parts[2], 1024)
    start = process_time()
    c, usage = m.counts(x, 65)
    n = c.sum(-1, dtype=np.int64)
    counting = process_time() - start
    rows = []
    for t, (curve, d) in plan.items():
        start = process_time()
        p = m.baseline(raw, x.reshape(-1, t), 65)
        query = process_time() - start
        start = process_time()
        b = g.predict(x, p, c, n, [d] * 8)
        write = process_time() - start
        direct = evaluate(p, y)
        online = evaluate(b, y)
        print(t, d, direct["bits"], online["bits"], online["right"], flush=True)
        rows.append(
            dict(t=t, choice=d, curve=curve, query=query, write=write, base=direct, online=online)
        )
    return dict(
        setup=setup,
        usage=usage,
        counting=counting,
        count_sha=m.digest(c.astype("<i2").tobytes()),
        results=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root")
    a = p.parse_args()
    doc = run(a.root, True)
    print(doc["setup"])
    Path("decouple.json").write_text(json.dumps(doc, allow_nan=False, indent=2) + "\n")
