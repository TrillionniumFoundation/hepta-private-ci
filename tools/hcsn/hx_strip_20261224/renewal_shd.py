"""Matched CPU ablation of HIA prices, transitions, common draws and full SHD predictions."""

import argparse
import json
from pathlib import Path
from time import process_time as cpu
import numpy as np
import torch
import renewal_hia as h
import renewal_reload as r


def stamp(f, *args):
    t = cpu()
    y = f(*args)
    return y, cpu() - t


def layer(block, x, offset):
    return np.ascontiguousarray((block(x) + offset).transpose(0, 1).numpy())


def tensor(x):
    return torch.from_numpy(x).transpose(0, 1).contiguous()


def reference(lib, u, out, events, n, seed):
    # Charge the random component separately by replaying *actual* rates.
    before = np.empty_like(u)
    before[0] = 0.5
    before[1:] = out[:-1] / 6 + 0.375
    u = u.clip(-24, 24)
    rates = np.empty(u.shape + (2,))
    code, tf = stamp(lib.rate_control, u, before, rates, u.size)
    assert code == 0
    v = np.empty_like(rates)
    code, th = stamp(lib.prices, u, before, v, u.size)
    assert code == 0
    err = np.abs(rates - v).max(axis=(0, 1, 2)).tolist()
    td = 0.0
    if n:
        replay = np.empty_like(events)
        ready = np.empty(u.shape[1:], dtype=np.int32)
        code, td = stamp(lib.draw_control, rates, replay, ready, ready.size, len(u), n, seed)
        assert code == 0 and np.array_equal(replay, events)
    return [tf, th, td], err


def scores(x, w, b):
    z = tensor(x).flatten(1)
    return torch.einsum("nd,kdc->knc", z, w) + b[:, None, :]


def compare(x, y):
    return float(np.max(np.abs(x - y)))


@torch.no_grad()
def run(lib, row, root, cache, limit=None):
    _, _, x, y, _ = r.data(root, row["split"], row["index"])
    net = r.restore(row, cache).double()
    x, y = x[:limit].double(), y[:limit]
    u, t1 = stamp(layer, net.blocks[0], x, net.offset)
    seed = 72311 + row["seed"] * 173
    swap = (row["index"] + int(row["method"] == "bp") + int(row["bias"] > 0.5)) % 2
    v = {}
    for flag in (swap, 1 - swap):
        (signal, _, _), tm = stamp(h.roll, lib, u, 0, flag, seed)
        drive, t2 = stamp(layer, net.blocks[1], tensor(signal), net.offset)
        v[flag] = (drive, tm, t2, signal)
    peak1 = compare(v[0][3], v[1][3])
    drive = compare(v[0][0], v[1][0])
    ref = net.last_input(x)
    assert (ref - tensor(v[0][0])).abs().max() < 1.0e-10
    cases = []
    for j, n in enumerate([0, *r.a.POPS]):
        c = row["cases"][max(j - 1, 0)]
        w, b = (t[[0, 6]] for t in r.weights(row, c, cache))
        paths = {}
        for flag in (swap, 1 - swap):
            (out, events, _), elapsed = stamp(h.roll, lib, v[flag][0], n, flag, seed + n)
            q, head = stamp(scores, out, w, b)
            assert torch.isfinite(q).all()
            pred = q.argmax(2)
            paths[flag] = (out, events, q, pred, [elapsed, head])
        l, d = paths[0], paths[1]
        clocks, price = reference(lib, v[0][0], l[0], l[1], n, seed + n)
        if not n:
            assert (r.a.path(ref) - tensor(l[0])).abs().max() < 1.0e-10
        diff = l[1] != d[1]
        changed = diff.any(axis=(0, 2))
        unchanged = ~changed
        counts = [
            [int(((p[1].astype(np.int64) >> k) & 65535).sum()) for k in (16, 0)] for p in (l, d)
        ]
        correct = [(p[3] == y).sum(1).tolist() for p in (l, d)]
        flip = l[3] != d[3]
        gap = (l[2] - d[2]).abs().amax(2)
        top = l[2].topk(2, dim=2).values
        near = top[:, :, 0] - top[:, :, 1] <= 2 * gap
        assert not (flip & ~near).any()
        cases.append(
            dict(
                n=n,
                peak=compare(l[0], d[0]),
                same=compare(l[0][:, unchanged], d[0][:, unchanged]),
                event=int(diff.sum()),
                sample=int(changed.sum()),
                count=counts,
                correct=correct,
                flip=flip.sum(1).tolist(),
                cleanflip=flip[:, unchanged].sum(1).tolist(),
                near=near.sum(1).tolist(),
                logit=gap.amax(1).tolist(),
                clean=gap[:, unchanged].amax(1).tolist(),
                predictions=[r.a.fingerprint(p[3].byte()) for p in (l, d)],
                head=c["model"],
                time=[l[4], d[4], clocks],
                price=price,
            )
        )
    return dict(
        id=r.record(row),
        model=row["model"],
        test=len(y),
        clips=[int((np.abs(q) > 24).sum()) for q in (u, v[0][0], v[1][0])],
        peak1=peak1,
        drive=drive,
        time=[t1, v[0][1], v[1][1], v[0][2], v[1][2]],
        cases=cases,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("root", "cache", "records", "object", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--indices", type=int, nargs="+", default=list(range(5)))
    opt = p.parse_args()
    torch.set_num_threads(1)
    lib = h.setup(h.interface(opt.object, True))
    result = []
    for i in opt.indices:
        for row in r.load_rows(opt.records, i):
            if not result:
                run(lib, row, opt.root, opt.cache, 64)
            a = run(lib, row, opt.root, opt.cache)
            result.append(a)
            print(
                a["id"],
                [v["event"] for v in a["cases"]],
                [v["flip"] for v in a["cases"]],
                flush=True,
            )
            opt.output.write_text(json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n")
