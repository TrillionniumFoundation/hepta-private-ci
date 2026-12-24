"""No official test file is used here. Rebuild validation from held-out training speakers."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time as tick
import numpy as np
import torch
from shd_bench import SEEDS, model, fit
from speech_projection import direct, initialize, count, search, train


def run(root, folds):
    import chart_device as m

    torch.set_num_threads(1)
    meta = json.loads(Path("speech_folds.json").read_text())
    base = m.Learnable(70).float()
    rows = []
    for i in folds:
        seed = SEEDS[i]
        rec = meta[i]
        people = rec["speakers"]
        with np.load(root / f"fold_{i}.npz", allow_pickle=False) as f:
            arrays = [f[f"arr_{j}"] for j in range(5)]
        assert [sha256(a.tobytes()).hexdigest() for a in arrays] == rec["inputs"]
        data = tuple(map(torch.from_numpy, arrays))
        x, y, v, u, h = data

        def fresh():
            return model(base, m, "hcsn", seed)

        fit(fresh(), x[:40], y[:40], seed, 1)

        @torch.no_grad()
        def report(net, epoch):
            scores = torch.cat([net(b) for b in v.split(256)])
            return dict(correct=count(scores, u, h, people))

        live = fresh()
        t = tick()
        direct(live, m, x, y, seed)
        cost = tick() - t
        original = report(live, 0)
        original.update(fit=cost, validation=tick() - t - cost)
        net = fresh()
        t = tick()
        grid = search(net, m, data, seed, people)
        elapsed = tick() - t
        assert grid[0] == original["correct"]
        row = dict(seed=seed, fold=i, original=original, grid=grid, search=elapsed)
        for kind in (("bp", "warm") if i % 2 == 0 else ("warm", "bp")):
            net = fresh()
            t = tick()
            if kind == "warm":
                initialize(net, m, x, y, seed)
            row[kind] = train(net, x, y, seed, report, tick() - t)
        print(
            i,
            grid[0],
            row["bp"][-1]["correct"],
            row["warm"][-1]["correct"],
            file=sys.stderr,
            flush=True,
        )
        rows.append(row)
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("folds", type=int, nargs="+", choices=range(5))
    a = p.parse_args()
    print(json.dumps(run(a.root, a.folds), allow_nan=False, separators=(",", ":")))
