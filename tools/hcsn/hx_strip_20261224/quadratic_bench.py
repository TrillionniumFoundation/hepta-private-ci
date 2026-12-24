"""Class-disjoint ten-way HCSN experiment. Query phase never uses task identity."""

import argparse
import importlib.util
import json
from hashlib import sha256
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
from quadratic_readout import MIX, pack_class, factor, scoring, lower_cost_linear


def digest(a):
    return sha256(a.byte().cpu().contiguous().numpy().tobytes()).hexdigest()


@torch.no_grad()
def experiment(m, source, smoke):
    torch.set_num_threads(1)
    torch.manual_seed(61)
    values = [
        torch.as_tensor(a, dtype=torch.long if i % 2 else torch.float32)
        for i, a in enumerate(source())
    ]
    tick = time.process_time
    t = tick()
    X, V, E = [torch.cat([m.descriptor(b / 255) for b in a.split(1024)]) for a in values[::2]]
    feature = tick() - t
    Y, u, z = values[1::2]
    data = torch.cat([V, E])
    op = m.FastNet(64, True).float().transport
    op(torch.zeros(1, 8, 40))
    rows = []
    for seed in m.SEEDS_LARGE[: 1 if smoke else 5]:
        rng = torch.Generator().manual_seed(seed)
        rotation = torch.linalg.qr(torch.randn(64, 64, dtype=torch.double, generator=rng)).Q.float()
        plan = [(w, k) for w in (40, 64) for k in ("affine", "tanh", "boundary")]
        random.Random(seed).shuffle(plan)
        for w, k in plan:
            p = w * 8
            W = rotation[:, :w].contiguous()

            def transform(A):
                d = ((A - 0.125) @ W) * 3.0
                result = op(d) if k == "boundary" else d.tanh() if k == "tanh" else d
                return result.flatten(1)

            t = tick()

            def arrive(c):
                # One class leaves behind only its count, half-precision mean and triangle.
                a = torch.cat([transform(r) for r in X[Y == c].split(1024)])
                return pack_class(a)

            old = [arrive(c) for c in range(5)]
            old_time = tick() - t
            t = tick()
            new = [arrive(c) for c in range(5, 10)]
            new_time = tick() - t
            t = tick()
            factors = factor(old + new, p)
            cost = tick() - t
            t = tick()
            packed = [tuple(r.float() for r in record) for record in factors]
            dx = torch.cat([transform(q) for q in data.split(1024)])
            moments = scoring(packed, dx)
            wall = tick() - t
            if not moments.isfinite().all():
                raise ArithmeticError("nonfinite scores")
            t = tick()
            coef, intercept = lower_cost_linear(old + new, p)
            linear_time = tick() - t
            t = tick()
            linear_scores = dx @ coef.float() + intercept.float()
            linear_query = tick() - t
            pred = moments.argmax(-1)
            check = linear_scores.argmax(-1)
            changed = int((check != pred[:, MIX.index(1.0)]).sum())
            delta = linear_scores - moments[:, MIX.index(1.0)]
            deviation = float((delta - delta.mean(-1, keepdim=True)).abs().max())

            def report(r):
                val, test = r.split([len(u), len(z)])
                return dict(
                    valid=int((val == u).sum()),
                    counts=[int(((test == z) & mask).sum()) for mask in (z < 5, z >= 5)],
                    hash=digest(test),
                )

            row = dict(
                kind=k,
                width=w,
                seed=seed,
                storage=sum(b.bytes() for b in old),
                old=old_time,
                new=new_time,
                fit=cost,
                query=wall,
                linear_fit=linear_time,
                linear_query=linear_query,
                linear=report(check),
                maximum=deviation,
                changed=changed,
                results=[report(v) for v in pred.unbind(1)],
            )
            print(
                m.DOMAIN,
                w,
                k,
                seed,
                [sum(c["counts"]) for c in row["results"]],
                changed,
                file=sys.stderr,
                flush=True,
            )
            rows.append(row)
    return dict(
        dataset="smoke" if smoke else m.DATA,
        domain=m.DOMAIN,
        device="cpu",
        torch=str(torch.__version__),
        feature=feature,
        mixtures=MIX,
        results=rows,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("module", type=Path)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()
    spec = importlib.util.spec_from_file_location("source_model", args.module)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    def data():
        if args.smoke:
            g = np.random.default_rng(14)
            return [
                v
                for n in (600, 140, 180)
                for v in (g.integers(0, 256, (n, 28, 28), dtype="u1"), np.arange(n) % 10)
            ]
        if args.cache:
            with np.load(args.cache, allow_pickle=False) as f:
                return tuple(f["arr_" + str(i)] for i in range(6))
        return m.images()

    print(json.dumps(experiment(m, data, args.smoke), separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
