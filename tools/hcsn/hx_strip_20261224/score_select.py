"""Choose one mixture from training speakers. No official test files are accessed."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from time import process_time
import numpy as np
import torch
from score_edit import collect, edit
from shd_bench import SEEDS, model
from speech_projection import geometry, head, count


def choose(rows):
    assert [a["fold"] for a in rows] == list(range(5))
    assert [v for a in rows for v in a["speakers"]] == [0, 1, 2, 3, 6, 7, 8, 9, 10, 11]
    all_scores = [
        sum(Fraction(c, d) for r in rows for c, d in zip(r["grid"][i], r["n"], strict=True)) / 10
        for i in range(11)
    ]
    j = all_scores.index(max(all_scores))
    return dict(grid=list(map(float, all_scores)), choice=j)


@torch.no_grad()
def validate(root):
    import chart_device as m

    torch.set_num_threads(1)
    folds = json.loads(Path("speech_folds.json").read_bytes())
    ref = [t for k in "abc" for t in json.loads(Path(f"voices_{k}.json").read_bytes())]
    rows = []
    base = m.Learnable(70).float()
    for i, seed in enumerate(SEEDS):
        info = folds[i]
        people = info["speakers"]
        t = process_time()
        with np.load(root / f"fold_{i}.npz", allow_pickle=False) as f:
            arrays = [f[f"arr_{j}"] for j in range(5)]
        assert [sha256(a.tobytes()).hexdigest() for a in arrays] == info["inputs"]
        x, y, v, u, h = map(torch.from_numpy, arrays)
        net = model(base, m, "hcsn", seed)
        a, Y = geometry(net, m, x, y, seed, 0)
        head(net, a, Y, 0)
        training = net.head(a.flatten(1))
        testing = net.head(torch.cat([net.encode(b) for b in v.split(256)]))
        setup = process_time() - t
        t = process_time()
        packet = collect(training, y)
        E = edit(packet)
        grid = [count(E.mix(j / 10).apply(testing), u, h, people) for j in range(11)]
        search = process_time() - t
        assert grid[0] == ref[i]["grid"][0]
        rows.append(
            dict(
                fold=i,
                seed=seed,
                grid=grid,
                n=info["valid"],
                speakers=people,
                setup=setup,
                search=search,
                mismatch=[x - y for x, y in zip(grid[-1], ref[i]["grid"][3], strict=True)],
            )
        )
    return dict(folds=rows, rule=choose(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    print(json.dumps(validate(p.parse_args().root), separators=(",", ":"), allow_nan=False))
