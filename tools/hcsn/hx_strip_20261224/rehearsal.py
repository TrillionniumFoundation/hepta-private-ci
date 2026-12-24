"""Same old-data byte budgets for retained moments and raw-image replay."""

import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
from torch.nn.functional import cross_entropy

from moment_editor import Moments, moments, fit_moments, apply_proxy, chart


@torch.no_grad()
def pack(record):
    k = record.gram.shape[0]
    i, j = torch.triu_indices(k, k, device=record.gram.device)
    return torch.cat((record.gram[i, j], record.rhs.flatten())).float()


@torch.no_grad()
def unpack(values, k=513):
    count = k * (k + 1) // 2
    if values.shape != (count + 10 * k,) or values.dtype != torch.float32:
        raise ValueError("wrong record size or precision")
    i, j = torch.triu_indices(k, k, device=values.device)
    G = values.new_zeros(k, k, dtype=torch.double)
    G[i, j] = values[:count].double()
    G[j, i] = G[i, j]
    return Moments(G, values[count:].view(k, 10).double())


def replay(model, old, new, old_count, seed, epochs):
    """Use old buffer and new points only. Each epoch has the original class-group sizes."""
    model.train()
    opt = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=0.01)
    X = torch.cat([old[0], new[0]])
    Y = torch.cat([old[1], new[1]])
    rng = torch.Generator().manual_seed(seed + 5711)
    for _ in range(epochs):
        old_index = torch.randint(len(old[0]), (old_count,), generator=rng)
        every_new = torch.arange(len(new[0])) + len(old[0])
        ids = torch.cat([old_index, every_new])
        order = ids[torch.randperm(len(ids), generator=rng)].to(X.device)
        for j in order.split(512):
            opt.zero_grad(set_to_none=True)
            cross_entropy(model(X[j]), Y[j]).backward()
            opt.step()
    return model.eval()


def rehearse(m, source, smoke=False):
    torch.set_num_threads(1)
    torch.manual_seed(88)
    raw, y, v, u, e, z = source()
    pixels = torch.as_tensor(raw, dtype=torch.uint8).reshape(-1, 784)
    Y = torch.as_tensor(y, dtype=torch.long)

    def features(raw):
        return torch.cat(
            [m.descriptor(t.float() / 255.0) for t in torch.as_tensor(raw).split(1024)]
        )

    X = features(pixels)
    args = (
        features(v),
        torch.as_tensor(u, dtype=torch.long),
        features(e),
        torch.as_tensor(z, dtype=torch.long),
    )
    old = X[Y < 5], Y[Y < 5]
    new = X[Y >= 5], Y[Y >= 5]
    saved = torch.cat([pixels[Y < 5], Y[Y < 5, None].byte()], 1)
    tic = time.perf_counter
    t = tic()
    A = moments(*old)
    old_time = tic() - t
    t = tic()
    compact = pack(A)
    pack_time = tic() - t
    t = tic()
    B = moments(*new)
    new_time = tic() - t
    assert torch.equal(A.gram, A.gram.T) or (A.gram - A.gram.T).abs().max() < 1e-8
    calibration = chart(m.FastNet(64, True).double().transport)
    budgets = {"full": 8 * (A.gram.numel() + A.rhs.numel()), "compact": 4 * compact.numel()}
    epochs = 1 if smoke else 6
    result = []
    for seed in m.SEEDS_LARGE[: 1 if smoke else 5]:

        def fresh():
            torch.manual_seed(seed)
            return m.Compact("boundary", 64, 34).float()

        def report(model, t):
            elapsed = tic() - t
            vals, _ = m.scoring(model, *args)
            return dict(fit=elapsed, **vals)

        def project(a):
            proxy = fit_moments(a.merge(B), seed)
            return apply_proxy(fresh(), proxy, calibration, 0.02)

        t = tic()
        previous = m.gradient(fresh(), *old, seed, epochs)
        first = report(previous, t)
        shuffle = torch.randperm(len(saved), generator=torch.Generator().manual_seed(seed + 2126))
        rows = {}
        for name, nbytes in budgets.items():
            length = min(nbytes // 785, len(saved))
            if smoke:
                length = 150 if name == "full" else 70
            t = tic()
            buf = saved[shuffle[:length]].contiguous()
            save_cost = tic() - t
            assert buf.numel() <= nbytes and buf.element_size() == 1
            h = hashlib.sha256(buf.numpy().tobytes()).hexdigest()
            t = tic()
            x = features(buf[:, :784])
            labels = buf[:, 784].long()
            feature_cost = tic() - t
            replayed = x, labels
            t = tic()
            model = replay(deepcopy(previous), replayed, new, A.n, seed, epochs)
            bp = report(model, t)
            t = tic()
            subset = moments(x, labels)
            ratio = A.n / length
            estimate = Moments(subset.gram * ratio, subset.rhs * ratio)
            est = report(project(estimate), t)
            t = tic()
            fit = report(project(A if name == "full" else unpack(compact)), t)
            rows[name] = dict(
                images=length,
                payload=buf.numel(),
                digest=h,
                build=save_cost,
                feature=feature_cost,
                classes=labels.bincount(minlength=5).tolist(),
                bp=bp,
                estimated=est,
                summary=fit,
            )
        print(
            m.DOMAIN,
            seed,
            [
                (name, *(vals[k]["test"] for k in ("bp", "estimated", "summary")))
                for name, vals in rows.items()
            ],
            file=sys.stderr,
            flush=True,
        )
        result.append(dict(seed=seed, previous=first, arms=rows))
    return dict(
        domain=m.DOMAIN,
        dataset="smoke" if smoke else m.DATA,
        torch=str(torch.__version__),
        device="cpu",
        budgets=budgets,
        old_moments=old_time,
        new_moments=new_time,
        pack=pack_time,
        epochs=epochs,
        results=result,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("module", type=Path)
    ap.add_argument(
        "--cache", type=Path, help="split NPZ produced by an earlier, digest-checked images() call"
    )
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()
    spec = importlib.util.spec_from_file_location("split_model", args.module)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    def source():
        if args.smoke:
            gen = np.random.default_rng(22)
            return [
                a
                for n in (900, 140, 180)
                for a in (gen.integers(0, 256, (n, 28, 28), dtype="u1"), np.arange(n) % 10)
            ]
        if args.cache:
            with np.load(args.cache, allow_pickle=False) as f:
                return tuple(f["arr_" + str(i)] for i in range(6))
        return m.images()

    print(json.dumps(rehearse(m, source, args.smoke), separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
