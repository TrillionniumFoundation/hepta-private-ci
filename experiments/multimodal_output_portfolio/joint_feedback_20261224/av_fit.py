"""Freeze tables on actor-fold training predictions before outer evaluation."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import numpy as np

from av_data import identity, digest, dump
from av_opt import cases, Portfolio
from resource_opt import require


def solve(spec):
    folder = Path(os.environ["AV_CACHE"])
    lock = json.loads(Path("av-training.json").read_bytes())
    with np.load(folder / "av-train.npz", allow_pickle=False) as rows:
        data = dict(rows)
    require(identity(data) == lock["train"], "training identity")
    p = Portfolio(data, *spec)
    res = p.fit()
    x = np.array(res["x"])
    _, _, _, _, _, net, spent = p.value(x)
    require(np.all(x >= 0) and np.all(x <= p.upper) and (p.A @ x-p.B).max() <= 1.e-11 and
            spent.max() <= 15.+1.e-11, "training feasible")
    res.update(ce=p.events.value(net, "fixed")[0], resource=1.+p.w @ spent)
    return res


def fit():
    registry = dict(cases())
    with ProcessPoolExecutor(max_workers=3) as pool:
        records = dict(zip(registry, pool.map(solve, registry.values()), strict=True))
    folder = Path(os.environ["AV_CACHE"]) / "tables"
    folder.mkdir(mode=0o700, exist_ok=True)
    for name, row in records.items():
        dest = folder / (name + ".npy")
        np.save(dest, np.asarray(row.pop("x")), allow_pickle=False)
        row["table"] = digest(dest)
    names = ("av_fit.py", "av_opt.py", "av_data.py", "resource_opt.py", "downside.py",
             "switch.py", "av_extract.py", "av_stage.py", "ACTORS.md")
    return dict(locked={name: digest(name) for name in names}, inputs=digest("av-training.json"),
                prefix=digest("av-prefix.json"), policies=records,
                worst_gap=max(r["gap"] for r in records.values()))


if __name__ == "__main__":
    os.umask(0o077)
    result = fit()
    dump(Path("av-freeze.json"), result)
    print(len(result["policies"]), result["worst_gap"])
