"""Read the causal and offline ten millisecond SHD representations with unchanged supervised models."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
import time
import numpy as np
import torch

from auditory_bench import MATCHED
from progress_clock import MODES
from shd_bench import arrays, SEEDS, model, fit, write


def features(root, name):
    info = json.loads(Path("progress_clock.json").read_text())[name]
    _, y, _, _, z, h = arrays(root)
    with np.load(root / (name + ".npz"), allow_pickle=False) as f:
        a, b = f["arr_0"], f["arr_1"]
    for v, k in zip((a, b), ("train", "test"), strict=True):
        if sha256(v.tobytes()).hexdigest() != info[k]["digest"]:
            raise ValueError("bad progress inputs")
    a, b = (torch.from_numpy(q).float().log1p() for q in (a, b))
    sd, center = torch.std_mean(a, (0, 1), correction=0)
    scale = sd.clamp_min(0.001)
    return (a - center) / scale, y, (b - center) / scale, z, h


def evaluate(root, clock):
    import chart_device as m

    torch.set_num_threads(1)
    t = time.process_time
    x, y, e, z, h = features(root, clock)
    base = m.Learnable(70).float()
    for kind in ("hcsn", "lif", "tanh", "attention"):
        fit(model(base, m, kind, 0), x[:32], y[:32], 0, 1)
    rows = []
    for seed in SEEDS:
        plan = list(MATCHED)
        random.Random(seed + 57).shuffle(plan)
        for kind in plan:
            net = model(base, m, kind, seed)
            start = t()
            if kind in ("write", "linear"):
                check = write(net, m, kind, x, y, seed)
                losses = []
            else:
                losses = fit(net, x, y, seed)
                check = None
            cost = t() - start
            with torch.no_grad():
                net.eval()
                start = t()
                logits = torch.cat([net(b) for b in e.split(256)])
                pred = logits.argmax(1)
                query = t() - start
                if not logits.isfinite().all():
                    raise ArithmeticError("bad score")
                same = z == pred
                row = dict(
                    seed=seed,
                    method=kind,
                    n=sum(p.numel() for p in net.parameters()),
                    correct=int(same.sum()),
                    speakers=torch.bincount(h[same], minlength=12).tolist(),
                    pred=sha256(pred.byte().numpy().tobytes()).hexdigest(),
                    fit=cost,
                    query=query,
                    check=check,
                    losses=losses,
                )
                rows.append(row)
                print(
                    clock, seed, kind, row["correct"], round(cost, 3), file=sys.stderr, flush=True
                )
    return dict(clock=clock, threads=1, torch=str(torch.__version__), results=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("clock", choices=MODES)
    args = p.parse_args()
    print(json.dumps(evaluate(args.root, args.clock), allow_nan=False, separators=(",", ":")))
