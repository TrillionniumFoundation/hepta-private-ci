"""Compare per-lane and per-block integer HIA aggregation using paired training grids."""

import argparse
from dataclasses import dataclass
from functools import reduce
import json
from pathlib import Path

import numpy as np
import torch
from group_hia import OBJECT, BLOCK, Record, Scorer, build, raw, stress, reference
from group_fit import views, match, features, elapsed
from script_view import create, fit, warmup, digest
from single_score import MomentScore, ranks


def encode(x, y, bits):
    if bits not in (8, 12, 16):
        raise ValueError("unsupported width")
    d = x.size(-1)
    both = torch.cat([x, y], -1).double()
    if len(x) % 6 or x.size(1) != 8 or not both.isfinite().all():
        raise ValueError("incomplete, nonfinite or invalid input")
    peak = both.abs().amax((0, 1))
    offset = 1 << (bits - 1)
    scale = torch.exp2(torch.ceil(torch.log2(peak / (offset - 1))).clamp_min(-30))
    q = torch.round(both / scale)
    assert scale.isfinite().all() and q.abs().max() < offset
    z = (q.long() + offset).unflatten(0, (-1, 6)).transpose(1, 2).flatten(0, 1)
    if bits > 8:
        p = 1 << (bits // 2)
        z = torch.cat((z % p, z // p), 2)
        # aL, bL, aH, bH -> aL, aH, bL, bH
        n = both.size(-1)
        z = torch.cat([z[:, :, :d], z[:, :, n : n + d], z[:, :, d:n], z[:, :, n + d :]], 2)
        d *= 2
    assert z.min() >= 0 and z.max() <= 255
    return z.byte().contiguous().numpy(), d, q * scale, tuple(scale.tolist())


def unpack(z, d, bits):
    if bits == 8:
        return z.astype(np.int64)
    a, b = np.hsplit(z.reshape(-1, z.shape[-1]), [d])

    def join(m):
        lo, hi = np.hsplit(m.astype(np.int64), 2)
        return lo + (hi << (bits // 2))

    return np.column_stack([join(a), join(b)]).reshape(len(z), 6, -1)


def fold(m, p, i, j):
    return m[:i, :j] + p * (m[i:, :j] + m[:i, j:]) + p * p * m[i:, j:]


@dataclass
class Wide:
    record: Record
    bits: int
    grid: tuple
    decoded: np.ndarray

    def matrices(self):
        a = self.record.a
        d = len(self.record.grid)
        n = 48 * len(self.record.keys)
        w = self.record.words.astype(np.int64)
        end = d + d * (d + 1) // 2
        s = w[:d]
        r = np.zeros((d, d), np.int64)
        i, j = np.triu_indices(d)
        r[i, j] = r[j, i] = w[d:end]
        h = w[end:].reshape(a, -1)
        b = d - a
        if self.bits > 8:
            p = 1 << (self.bits // 2)
            a, b = a // 2, b // 2
            ids = np.r_[0:a, 2 * a : 2 * a + b, a : 2 * a, 2 * a + b : d]
            d = a + b
            s = s[ids]
            s = s[:d] + p * s[d:]
            r = fold(r[ids][:, ids], p, d, d)
            h = fold(h, p, a, b)
        x = self.decoded.reshape(-1, d)
        group = self.decoded.sum(1)
        # Exact binary64 products also verify the recombination independent of the C bridge.
        assert len(x) == n and np.array_equal(x.sum(0), s)
        assert np.array_equal(x.astype(float).T @ x, r)
        assert np.array_equal(group[:, :a].astype(float).T @ group[:, a:], h)
        s, r, h = (torch.from_numpy(q).double() for q in (s, r, h))
        step = torch.tensor(self.grid, dtype=torch.double)
        mu = (s / n - (1 << (self.bits - 1))) * step
        cov = (r / n - torch.outer(s / n, s / n)) * torch.outer(step, step)
        C = (6 * r[:a, a:] - h) / (6 * n) * torch.outer(step[:a], step[a:])
        A, B = cov[:a, :a].clone(), cov[a:, a:].clone()
        for m in (A, B):
            m.diagonal().add_(0.1 * m.diag().mean())
        return mu[:a], mu[a:], A, B, C


def benchmark(libs, z, d, truth):
    old, fast = libs
    cases = [("old", old, True), ("block", fast, True), ("C", fast, False)]
    times = {name: [] for name, _, _ in cases}
    for i in range(4):
        j = i % 3
        for name, lib, flag in cases[j:] + cases[:j]:
            data, t = elapsed(lambda: raw(lib, z, d, flag))
            assert np.array_equal(data, truth)
            if i:
                times[name].append(t)
    return times


def test_grid(x, y, tests, libs, old, bits, full):
    z, d, q, grid = encode(x, y, bits)
    ref = reference(z, d)
    times = benchmark(libs, z, d, ref)
    ids = range(168)
    # Grid used for merging describes source planes. The scale and offset of the
    # recombined record are applied to Wide below.
    step = grid if bits == 8 else (grid[: d // 2] * 2 + grid[d // 2 :] * 2)
    parts = [
        Record.make(libs[1], z[i * 8 : (i + 42) * 8], d, step, ids[i : i + 42])
        for i in range(0, 168, 42)
    ]
    total = reduce(Record.merge, reversed(parts))
    assert np.array_equal(total.words, ref)
    if bits == 8:
        assert grid == tuple(old["grid"]) and total.digest() == old["timing"]["digests"][0]
    w = Wide(total, bits, grid, unpack(z, d, bits))
    op = Scorer(w)
    if bits == 8:
        assert all(
            torch.equal(x0, x1) for x0, x1 in zip(w.matrices(), total.matrices(), strict=True)
        )
    rounded = MomentScore(q[:, :, : x.size(-1)], q[:, :, x.size(-1) :], True)
    err = float((op.W - rounded.W).abs().max())
    torch.testing.assert_close(op.W, rounded.W, atol=1e-9, rtol=1e-8)
    result = []
    for j, (f, g, u, n) in enumerate(tests):
        v = match(full, f, g, n)
        h = match(op, f, g, n)
        r = match(rounded, f, g, n)
        for k in (0, 1):
            a = v[k]
            b = h[k]
            c = r[k]
            torch.testing.assert_close(b, c, atol=1e-8, rtol=1e-10)
            top, approx, redo = (s == s.max(2, keepdim=True).values for s in (a, b, c))
            assert torch.equal(approx, redo)
            ref0 = old["report"][2 * j + k]
            assert digest(a) == ref0["hashes"][0]
            if bits == 8:
                assert digest(b) == ref0["hashes"][1]
            gaps = a.topk(2, dim=2).values
            gap = gaps[:, :, 0] - gaps[:, :, 1]
            delta = (b - a).abs().amax(2)
            changed = (top != approx).any(2)
            assert not (changed & (gap > 2 * delta)).any()
            result.append(
                dict(
                    changed=int(changed.sum()),
                    safe=int((gap > 2 * delta).sum()),
                    max_gap=float(gap[changed].max()) if changed.any() else None,
                    max_error=float(delta.max()),
                    replay=float((b - c).abs().max()),
                    scores=ranks(b, u, n),
                    digest=digest(b),
                )
            )
    return dict(
        bits=bits,
        count=total.words.nbytes,
        record=total.digest(),
        weight_error=err,
        times=times,
        report=result,
    )


@torch.no_grad()
def trial(net, x, y, sets, libs, g, s):
    val = views(net, sets, s["predictions"])
    train = features(net, x)
    full = MomentScore(train, y.double(), True)
    return [test_grid(train, y.double(), val, libs, g, bits, full) for bits in (8, 12, 16)]


def run(args):
    torch.set_num_threads(1)
    torch.backends.mha.set_fastpath_enabled(False)
    libs = build(args.old), build(args.block, block=True)
    assert [stress(lib) for lib in libs] == [8, 8]
    task = args.task
    x, y, sets, meta = create(task)
    warmup(x, y)
    group = json.loads(Path(f"group_{task}.json").read_bytes())
    single = json.loads(Path(f"single_{task}.json").read_bytes())
    assert meta["refs"] == group["refs"]
    rows = []
    for v in group["rows"]:
        k, seed = v["method"], v["seed"]
        s = next(r for r in single if r["method"] == k and r["seed"] == seed)
        net = fit(k, x, y, seed)[0]
        levels = trial(net, x, y, sets, libs, v, s)
        rows.append(dict(method=k, seed=seed, levels=levels))
        print(
            task,
            k,
            seed,
            [sum(z["changed"] for z in level["report"]) for level in levels],
            flush=True,
        )
    with (args.dest / f"planes_{task}.json").open("x") as f:
        print(
            json.dumps(
                dict(task=task, objects=[OBJECT, BLOCK], rows=rows),
                separators=(",", ":"),
                allow_nan=False,
            ),
            file=f,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=("A", "V"))
    p.add_argument("dest", type=Path)
    p.add_argument("--old", type=Path, required=True)
    p.add_argument("--block", type=Path, required=True)
    run(p.parse_args())
