"""Record training-only normalization for deployment; no raw examples are retained."""

import argparse
import json
import math
import os
from pathlib import Path
import torch
import numpy as np


def export():
    from fusion import data
    from holdout import arrays

    x, _, _, g, _, manifest = data()
    z = arrays()
    root = Path(os.environ["AV_CACHE"])
    summary = dict(source=z["inputs"], views={})
    assert summary["source"][0] == manifest
    with np.load(root / "panel.npz", allow_pickle=False) as f, np.load(
        root / "followup.npz", allow_pickle=False
    ) as h:
        for k, name, sub in (("A", "audio", slice(0, 36)), ("V", "motion", slice(77, 109))):
            a = torch.from_numpy(f[name])
            fit = a[g == 0].double()
            assert len(fit) == 1008
            mu = fit.mean((0, 1))
            sd = fit.std((0, 1), correction=0)
            scale = math.sqrt(34 / int((sd > 1e-6).sum()))

            def prep(v):
                return (
                    (((v.double() - mu) / sd.clamp_min(1e-6)).clamp(-5.0, 5.0) * (sd > 1e-6))
                    * scale
                ).float()

            assert torch.equal(x[k], prep(a))
            assert torch.equal(z["new"][:, :, sub], prep(torch.from_numpy(h[name])))
            summary["views"][name] = dict(mean=mu.tolist(), sd=sd.tolist(), scale=scale)
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    data = export()
    if args.save:
        args.save.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n")
    else:
        assert data == json.loads(Path("roll_view_stats.json").read_text())
    print(data["source"], [len(v["mean"]) for v in data["views"].values()])
