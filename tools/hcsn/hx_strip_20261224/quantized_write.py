"""End-to-end class addition after native HIA accumulation of six quantized shards."""

import argparse
from functools import reduce
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import time
import numpy as np
import torch

from hia_moments import build, encode, merge, restore, OBJECT
from moment_editor import moments, fit_moments, apply_proxy, chart


def quantize(x):
    if not x.isfinite().all() or x.min() < 0 or x.max() > 1:
        raise ValueError("unit-interval descriptors expected")
    return (255 * x).round().byte()


@torch.no_grad()
def experiment(m, source, lib, smoke=False):
    torch.set_num_threads(1)
    torch.manual_seed(88)
    x, y, v, u, e, z = [
        torch.as_tensor(a, dtype=torch.long if i % 2 else torch.float32)
        for i, a in enumerate(source())
    ]

    def descriptors(q):
        return torch.cat([m.descriptor(t / 255) for t in q.split(1024)])

    X, V, E = [descriptors(t) for t in [x, v, e]]
    Q = quantize(X)
    vq, eq = [quantize(t).float() / 255 for t in [V, E]]
    args = V, u, E, z
    args_q = vq, u, eq, z
    t = time.process_time()
    parts = []
    for idx in (y < 5, y >= 5):
        for features, target in zip(Q[idx].tensor_split(3), y[idx].tensor_split(3), strict=True):
            parts.append(encode(lib, features, target))
    built = time.process_time() - t
    t = time.process_time()
    old = reduce(lambda a, b: merge(lib, a, b), parts[:3])
    new = reduce(lambda a, b: merge(lib, a, b), parts[3:])
    record = merge(lib, old, new)
    merged = time.process_time() - t
    back = reduce(lambda a, b: merge(lib, a, b), reversed(parts))
    assert np.array_equal(record, back)
    total = restore(record)
    # Integer products and sums are exact in binary64 for these data.
    t = time.process_time()
    raw = Q.flatten(1).double()
    mat = torch.cat([raw, torch.full((len(y), 1), 255.0, dtype=torch.double)], -1)
    G = mat.T @ mat / 65025
    H = mat.T @ (255 * torch.nn.functional.one_hot(y, 10).double()) / 65025
    reference = time.process_time() - t
    assert torch.equal(G, total.gram) and torch.equal(H, total.rhs)
    p = moments(X, y)
    relative = [float((a - b).norm() / b.norm()) for a, b in zip(total, p, strict=True)]
    zero = chart(m.FastNet(64, True).double().transport)
    rows = []
    for seed in m.SEEDS_LARGE[: 1 if smoke else 5]:
        proposal = fit_moments(total, seed)
        model = apply_proxy(m.Compact("boundary", 64, 34).float(), proposal, zero, 0.02)
        r, _ = m.scoring(model, *args)
        s, _ = m.scoring(model, *args_q)
        rows.append(dict(seed=seed, training_only=r, both=s, residual=proposal.residual))
        print(m.DOMAIN, seed, r["test"], s["test"], file=sys.stderr, flush=True)
    return dict(
        domain=m.DOMAIN,
        dataset="smoke" if smoke else m.DATA,
        object=OBJECT,
        torch=str(torch.__version__),
        n=len(y),
        parts=[int(a[-11]) // 65025 for a in parts],
        values=len(record),
        bytes=record.nbytes,
        digest=sha256(record.tobytes()).hexdigest(),
        max=int(record.max()),
        built=built,
        merged=merged,
        reference=reference,
        relative=relative,
        results=rows,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("module", type=Path)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--object", type=Path)
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()
    spec = importlib.util.spec_from_file_location("source_model", args.module)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    def data():
        if args.smoke:
            g = np.random.default_rng(23)
            return [
                v
                for n in (160, 40, 60)
                for v in (g.integers(0, 256, (n, 28, 28), dtype="u1"), np.arange(n) % 10)
            ]
        if args.cache:
            with np.load(args.cache, allow_pickle=False) as f:
                return tuple(f["arr_" + str(i)] for i in range(6))
        return m.images()

    print(
        json.dumps(
            experiment(m, data, build(args.object), args.smoke),
            separators=(",", ":"),
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
