"""Write fixed and packed moments, rebuild scores, and audit all near ties."""

import argparse
from functools import reduce
from hashlib import sha256
import json
from pathlib import Path
from time import process_time as tick
import torch

from compact_group import Compact, from_planes, bad_inputs
from group_hia import BLOCK, Record, Scorer, build
from group_fit import views, match, features
from script_view import create, fit, warmup, digest
from single_score import MomentScore
from plane_fit import encode


def margins(a, b, bits):
    top = a == a.max(-1, keepdim=True).values
    approx = b == b.max(-1, keepdim=True).values
    delta = b - a
    eq = delta.masked_fill(~top, -torch.inf).amax(-1) == delta.masked_fill(~top, torch.inf).amin(-1)
    first = top.long().argmax(-1, keepdim=True)
    gap = a.gather(-1, first) - a
    diff = delta.gather(-1, first) - delta
    basic = a.topk(2, dim=-1).values
    safe = basic[:, :, 0] - basic[:, :, 1] > 2 * delta.abs().amax(-1)
    spread = delta.amax(-1) - delta.amin(-1)
    shifted = eq & (top | (gap > spread.unsqueeze(-1))).all(-1)
    symmetric = eq & (top | (gap > diff.abs())).all(-1)
    direct = eq & (top | (gap + diff > 0)).all(-1)
    same = (top == approx).all(-1)
    assert (safe <= shifted).all() and (shifted <= symmetric).all() and (symmetric <= direct).all()
    assert torch.equal(direct, same)
    details = []
    if bits == 16:
        for i, j in (~safe).nonzero().tolist():
            details.append(
                dict(group=i, query=j, reference=a[i, j].tolist(), approximation=b[i, j].tolist())
            )
    return dict(
        exact=int(same.sum()),
        basic=int(safe.sum()),
        range=int(shifted.sum()),
        contrast=int(symmetric.sum()),
        ties=int((top.sum(-1) > 1).sum()),
        cases=details,
    )


def compress(lib, z, d, bits, grid, context, old):
    keys = range(168)
    plane = grid if bits == 8 else grid[: d // 2] * 2 + grid[d // 2 :] * 2
    shards = [
        Record.make(lib, z[k * 8 : (k + 42) * 8], d, plane, keys[k : k + 42])
        for k in range(0, 168, 42)
    ]
    prev = reduce(Record.merge, shards)
    assert prev.digest() == old["record"]
    start = tick()
    target = from_planes(prev, bits, grid, context)
    folded = tick() - start
    packed = target.encode()
    fixed = target.encode(False)
    assert Compact.decode(fixed).encode() == packed
    assert Compact.decode(packed).encode(False) == fixed
    first = tick()
    records = [Compact.decode(from_planes(h, bits, grid, context).encode()) for h in shards]
    total = reduce(Compact.combine, reversed(records))
    rest = total.combine(records[-1], True)
    assert rest.encode() == reduce(Compact.combine, records[:-1]).encode()
    assert total.encode() == packed == rest.combine(records[-1]).encode()
    merged = tick() - first

    def bench(fn):
        before = tick()
        for _ in range(10):
            fn()
        return (tick() - before) / 10

    info = dict(
        digest=sha256(packed).hexdigest(),
        fixed=len(fixed),
        packed=len(packed),
        shard=len(records[0].encode()),
        fold=folded,
        merge=merged,
        encode=bench(target.encode),
        decode=bench(lambda: Compact.decode(packed)),
    )
    return packed, info


@torch.no_grad()
def trial(task, net, x, y, sets, model, old, lib):
    inputs = views(net, sets, model["predictions"])
    train = features(net, x)
    # Bind to the exact ordered training features and targets. Do not store them on disk.
    context = sha256((task + digest(train) + digest(y)).encode()).digest()
    full = MomentScore(train, y.double(), True)
    levels = []
    for level in old["levels"]:
        bits = level["bits"]
        z, d, _, grid = encode(train, y.double(), bits)
        payload, info = compress(lib, z, d, bits, grid, context, level)
        # Only the payload crosses the model construction interface.
        op = Scorer(Compact.decode(payload))
        tests = []
        for j, (f, g, u, n) in enumerate(inputs):
            truth = match(full, f, g, n)
            candidates = match(op, f, g, n)
            for k, (a, b) in enumerate(zip(truth, candidates, strict=True)):
                ref = level["report"][2 * j + k]
                if digest(b) != ref["digest"]:
                    raise ArithmeticError(
                        ("score drift", model["method"], model["seed"], bits, j, k)
                    )
                verify = margins(a, b, bits)
                assert verify["basic"] == ref["safe"] and verify["exact"] == len(f) - ref["changed"]
                tests.append(dict(digest=digest(b), **verify))
        levels.append(dict(bits=bits, tests=tests, **info))
    return levels


def run(args):
    torch.set_num_threads(1)
    torch.backends.mha.set_fastpath_enabled(False)
    lib = build(args.object, block=True)
    rejected = bad_inputs()
    task = args.task
    x, y, sets, _ = create(task)
    warmup(x, y)
    fixed = json.loads(Path(f"planes_{task}.json").read_bytes())
    single = json.loads(Path(f"single_{task}.json").read_bytes())
    rows = []
    for v in fixed["rows"]:
        k, seed = v["method"], v["seed"]
        s = next(r for r in single if r["method"] == k and r["seed"] == seed)
        net = fit(k, x, y, seed)[0]
        levels = trial(task, net, x, y, sets, s, v, lib)
        rows.append(dict(method=k, seed=seed, levels=levels))
        print(task, k, seed, [v["packed"] for v in levels], flush=True)
    with (args.dest / f"compact_{task}.json").open("x") as f:
        print(
            json.dumps(
                dict(task=task, object=BLOCK, rejected=rejected, rows=rows),
                separators=(",", ":"),
                allow_nan=False,
            ),
            file=f,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=("A", "V"))
    p.add_argument("dest", type=Path)
    p.add_argument("--object", type=Path, required=True)
    run(p.parse_args())
