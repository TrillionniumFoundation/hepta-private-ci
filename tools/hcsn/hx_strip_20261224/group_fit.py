"""Train-only HIA moment construction. Reuse fixed held-out real features for scoring."""

import argparse
from functools import reduce
import json
from pathlib import Path
from statistics import median
from time import process_time as tick
import numpy as np
import torch
from group_hia import build, stress, Record, Scorer, raw, reference, prepare, restore, OBJECT
from script_view import create, fit, digest, warmup
from single_score import features, MomentScore, score, ranks


def elapsed(fn):
    start = tick()
    out = fn()
    return out, tick() - start


def measure(lib, z, a, ref):
    out = {}
    for flag, tag in ((0, "c"), (1, "hia")):

        def fn():
            return raw(lib, z, a, flag)

        assert np.array_equal(fn(), ref)
        timing = []
        for _ in range(3):
            h, t = elapsed(fn)
            assert np.array_equal(h, ref)
            timing.append(t)
        out[tag] = timing
    return out


def record(lib, z, a, grid):
    def make(i, j):
        return Record.make(lib, z[i * 8 : j * 8], a, grid, range(i, j))

    ref = reference(z, a)
    timing = measure(lib, z, a, ref)
    parts, shards = elapsed(lambda: [make(k, k + 42) for k in range(0, 168, 42)])
    total, merge = elapsed(lambda: reduce(Record.merge, parts))
    kept, remove = elapsed(lambda: total.remove(parts[-1]))
    restored, revive = elapsed(lambda: kept.merge(parts[-1]))
    rev = reduce(Record.merge, reversed(parts))
    assert np.array_equal(kept.words, reference(z[: 126 * 8], a))
    assert all(np.array_equal(r.words, ref) for r in (total, restored, rev))
    detail = dict(
        digests=[v.digest() for v in (total, kept, restored, rev)],
        shards=shards,
        merge=merge,
        remove=remove,
        revive=revive,
        payload=int(ref.nbytes),
        **timing,
    )
    return (total, kept, restored), detail


def views(net, sets, expected):
    def read(x):
        return torch.cat([net(q) for q in x.split(192)]).double()

    assert [digest(read(v[0])) for v in sets] == expected
    return [(features(net, x), target - mu, u, n) for x, target, mu, u, n in sets[1:]]


def match(op, f, g, n):
    a, b = op.maps(f, g)
    return [score(a, b, n, m) for m in ("dot", "cos")]


@torch.no_grad()
def run_one(net, x, y, sets, entry, lib):
    tests = views(net, sets, entry["predictions"])
    train, extraction = elapsed(lambda: features(net, x))
    y = y.double()
    width = train.size(2)
    (z, grid), quant = elapsed(lambda: prepare(train, y))
    assert z.shape == (1344, 6, width + y.size(2))
    decoded = restore(z, grid)
    inputs = torch.cat((train, y), 2)
    scale = torch.tensor(grid, dtype=torch.double)
    assert ((decoded - inputs).abs() <= scale * 0.5).all()
    full = MomentScore(train, y, True)
    rounded = MomentScore(decoded[:, :, :width], decoded[:, :, width:], True)
    (total, kept, reset), timing = record(lib, z, width, grid)
    hia, solve = elapsed(lambda: Scorer(total))
    short, back = Scorer(kept), Scorer(reset)
    werr = float((rounded.W - hia.W).abs().max())
    torch.testing.assert_close(hia.W, rounded.W, atol=1e-9, rtol=1e-8)
    assert torch.equal(back.W, hia.W)
    report = []
    for (f, g, u, n), before in zip(tests, entry["scores"], strict=True):
        res = [match(v, f, g, n) for v in (full, rounded, hia, short, back)]
        for i, method in enumerate(("shared", "shared_cos")):
            p, q, h, d, revert = [v[i] for v in res]
            assert torch.equal(h, revert) and torch.isfinite(h).all()
            err = float((q - h).abs().max())
            torch.testing.assert_close(h, q, atol=1e-8, rtol=1e-10)
            prior = ranks(p, u, n)
            assert prior == before[method]
            selected = [(s == s.max(2, keepdim=True).values) for s in (p, q, h, d)]
            assert torch.equal(selected[1], selected[2])
            report.append(
                dict(
                    method=method,
                    rows=len(f),
                    maximum=err,
                    drift=float((p - h).abs().max()),
                    base=prior,
                    quantized=ranks(h, u, n),
                    fewer=ranks(d, u, n),
                    changed=int((selected[0] != selected[2]).any(2).sum()),
                    removed=int((selected[2] != selected[3]).any(2).sum()),
                    hashes=[digest(s) for s in (p, h, d, revert)],
                )
            )
    return dict(
        width=width,
        weights=hia.W.numel(),
        grid=grid,
        quant=quant,
        extract=extraction,
        solve=solve,
        werr=werr,
        timing=timing,
        report=report,
    )


def main(args):
    torch.set_num_threads(1)
    torch.backends.mha.set_fastpath_enabled(False)
    lib = build(args.object)
    rejected = stress(lib)
    task = args.task
    x, y, sets, meta = create(task)
    warmup(x, y)
    src = json.loads(Path(f"single_{task}.json").read_bytes())
    rows = []
    for r in src:
        method, seed = r["method"], r["seed"]
        if method not in ("hcsn", "write", "wide12", "frame"):
            continue
        net = fit(method, x, y, seed)[0]
        result = run_one(net, x, y, sets, r, lib)
        rows.append(dict(method=method, seed=seed, **result))
        print(task, method, seed, median(result["timing"]["hia"]), result["werr"], flush=True)
    with (args.out / f"group_{task}.json").open("x") as f:
        print(
            json.dumps(
                dict(task=task, refs=meta["refs"], object=OBJECT, rejected=rejected, rows=rows),
                allow_nan=False,
                separators=(",", ":"),
            ),
            file=f,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=("A", "V"))
    p.add_argument("out", type=Path)
    p.add_argument("--object", type=Path, required=True)
    main(p.parse_args())
