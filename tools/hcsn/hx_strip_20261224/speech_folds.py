"""Build five speaker-disjoint views, fitting progress and scaling within each fold."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np
import torch
from auditory_clock import collect
from progress_clock import counts, fit_clock, convert


def folds(root):
    with np.load(root / "bins.npz", allow_pickle=False) as f:
        y, h = f["arr_1"], f["arr_2"]
    info = json.loads(Path("shd_counts.json").read_text())["train"]
    assert [sha256(a.tobytes()).hexdigest() for a in (y, h)] == info["digest"][1:]
    source = counts(collect(root, "train"))
    t = time.process_time
    result = []
    for i, people in enumerate(np.unique(h).reshape(-1, 2)):
        mask = np.isin(h, people)
        t0 = t()
        W = fit_clock(source[~mask], True)
        f = t() - t0
        t0 = t()
        train, valid = (
            torch.from_numpy(convert(source[b], W)[0]).float().log1p() for b in (~mask, mask)
        )
        sd, c = torch.std_mean(train, (0, 1), correction=0)
        sd = sd.clamp_min(0.001)
        row = ((train - c) / sd).numpy(), y[~mask], ((valid - c) / sd).numpy(), y[mask], h[mask]
        e = t() - t0
        np.savez(root / f"fold_{i}.npz", *row)
        r = dict(
            fold=i,
            speakers=people.tolist(),
            ntrain=len(train),
            valid=[int((h == v).sum()) for v in people],
            fit=f,
            convert=e,
            hash=sha256(W.tobytes()).hexdigest(),
            inputs=[sha256(a.tobytes()).hexdigest() for a in row],
        )
        result.append(r)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    torch.set_num_threads(1)
    print(json.dumps(folds(p.parse_args().root), allow_nan=False, separators=(",", ":")))
