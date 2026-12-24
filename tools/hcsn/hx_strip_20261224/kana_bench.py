"""Transfer fixed readouts to unseen characters. Validation choices are made before test lookup."""

import argparse
import json
from pathlib import Path
from statistics import median
import random
import sys
import time
import torch
from quadratic_readout import MIX, pack_class, factor, scoring, lower_cost_linear
from quadratic_bench import digest
from spectral_head import compress
from kana_source import inputs

RANKS = (0, 4, 16, 64, 320)


@torch.no_grad()
def measure(m, data):
    torch.set_num_threads(1)
    torch.manual_seed(61)
    tick = time.process_time
    values = [
        torch.as_tensor(a, dtype=torch.long if i % 2 else torch.float32) for i, a in enumerate(data)
    ]
    t = tick()
    X, V, E = [torch.cat([m.descriptor(b / 255) for b in a.split(1024)]) for a in values[::2]]
    feature = tick() - t
    Y, u, z = values[1::2]
    op = m.FastNet(64, True).float().transport
    op(torch.zeros(1, 8, 40))
    rows = []
    for seed in m.SEEDS_LARGE[:5]:
        rng = torch.Generator().manual_seed(seed)
        W = (
            torch.linalg.qr(torch.randn(64, 64, dtype=torch.double, generator=rng))
            .Q.float()[:, :40]
            .contiguous()
        )
        plan = ["affine", "tanh", "boundary"]
        random.Random(seed).shuffle(plan)
        for k in plan:

            def transform(A):
                d = ((A - 0.125) @ W) * 3.0
                result = op(d) if k == "boundary" else d.tanh() if k == "tanh" else d
                return result.flatten(1)

            def arrive(c):
                return pack_class(torch.cat([transform(r) for r in X[Y == c].split(1024)]))

            t = tick()
            old = [arrive(c) for c in range(5)]
            old_time = tick() - t
            t = tick()
            records = old + [arrive(c) for c in range(5, 10)]
            new_time = tick() - t
            p = 320
            t = tick()
            factors = factor(records, p)
            packed = [tuple(r.float() for r in record) for record in factors]
            fit = tick() - t
            t = tick()
            common = lower_cost_linear(records, p)
            linear = tick() - t

            def encode(a):
                return torch.cat([transform(b) for b in a.split(1024)])

            def select(mask):
                t = tick()
                scores = scoring(packed, encode(V[mask]))
                n = (scores.argmax(-1) == u[mask, None]).sum(0)
                j = int(n.argmax())
                return dict(correct=n.tolist(), choice=j, cpu=tick() - t)

            by_new = select(u >= 5)
            by_both = select(torch.ones_like(u, dtype=torch.bool))
            t = tick()
            dx = encode(E)
            encoding = tick() - t
            t = tick()
            scores = scoring(packed, dx)
            query = tick() - t
            if not scores.isfinite().all():
                raise ArithmeticError("nonfinite likelihood")
            pred = scores.argmax(-1)
            j = MIX.index(0.9)

            def report(h):
                return dict(
                    counts=[int(((h == z) & mask).sum()) for mask in (z < 5, z >= 5)],
                    hash=digest(h),
                )

            ranks = list(RANKS)
            random.Random(seed + 331).shuffle(ranks)
            compressed = []
            for rank in ranks:
                t = tick()
                small, discard = compress(factors, common, 0.9, rank)
                building = tick() - t
                scores_small = small.scores(dx)
                if not scores_small.isfinite().all():
                    raise ArithmeticError("nonfinite score")
                costs = []
                for _ in range(3):
                    t = tick()
                    small.scores(dx)
                    costs.append(tick() - t)
                out = scores_small.argmax(1)
                gap = scores_small - scores[:, j]
                compressed.append(
                    dict(
                        rank=rank,
                        bytes=small.bytes(),
                        cpu=median(costs),
                        fit=building,
                        residual=float(discard.mean()),
                        changed=int((out != pred[:, j]).sum()),
                        fixed=int(((out == z) & (pred[:, j] != z)).sum()),
                        broken=int(((out != z) & (pred[:, j] == z)).sum()),
                        error=float((gap - gap.mean(-1, keepdim=True)).abs().max()),
                        **report(out)
                    )
                )
            rows.append(
                dict(
                    seed=seed,
                    kind=k,
                    old=old_time,
                    new=new_time,
                    fit=fit,
                    linear=linear,
                    storage=sum(x.bytes() for x in old),
                    new_validation=by_new,
                    validation=by_both,
                    encode=encoding,
                    query=query,
                    results=[report(q) for q in pred.unbind(1)],
                    ranks=compressed,
                )
            )
            print(
                seed,
                k,
                [sum(v["counts"]) for v in rows[-1]["results"]],
                [(r["rank"], r["changed"]) for r in compressed],
                flush=True,
                file=sys.stderr,
            )
    return dict(
        domain=m.DOMAIN,
        dataset=m.DATA,
        torch=str(torch.__version__),
        device="cpu",
        feature=feature,
        mixtures=MIX,
        results=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("module", type=Path)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(measure(*inputs(args.module, args.root)), separators=(",", ":"), allow_nan=False)
    )
