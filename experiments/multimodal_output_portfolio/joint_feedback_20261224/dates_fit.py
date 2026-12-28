"""Freeze four-date action maps. Keep all per-record and per-table choices private."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump, identity
from dates_opt import Allocation, choices, FEES, SIG, SUBSETS, RISKS
from resource_opt import require


def run(item):
    name, spec = item
    root = Path(os.environ["AV_CACHE"])/"dates"
    inputs = json.loads(Path("dates-data.json").read_bytes())
    with np.load(root/(spec[0]+".npz"), allow_pickle=False) as f:
        data = dict(f)
    require(inputs["sets"][spec[0]]["data"] == identity(data), "dataset")
    p = Allocation(data, *spec)
    f = p.fit()
    x = f.pop("x")
    require((p.A @ x-p.B).max() <= 1.e-11 and x.min() >= 0. and
            (x <= p.upper).all(), "all histories")
    val, _, _, _, _, y, cost = p.value(x)
    require(abs(val-f["value"]) < 1.e-11 and (cost+FEES).max() < 16.+1.e-11, "feasible")
    path = root / (name+".npy")
    np.save(path, x, allow_pickle=False)
    return dict(**f, table=digest(path), dimension=int(p.free.sum()),
                tree=[len(a.mass) for a in p.events.end], use=(p.w @ cost).tolist(),
                scores={risk: p.events.value(y, risk)[0] for risk in RISKS})


def train():
    inputs = json.loads(Path("dates-data.json").read_bytes())
    require(inputs["code"] == digest("dates_data.py") and
            inputs["source"] == digest("novel-freeze.json") and
            inputs["panel"] == digest("av-training.json"), "parent")
    items = dict(choices())
    with ProcessPoolExecutor(max_workers=3) as pool:
        policies = dict(zip(items, pool.map(run, items.items()), strict=True))
    for subset in SUBSETS:
        for risk in RISKS:
            shared = policies[f"{subset}_{risk}_single"]["value"]
            for kind in SIG:
                key = f"{subset}_{risk}_{kind}_"
                a, b, c = (policies[key+m] for m in ("preset", "feedback", "wait"))
                require(a["value"]+a["gap"] >= shared-1.e-9 and
                        b["value"]+b["gap"] >= max(a["value"], c["value"])-1.e-9, "nesting")
    return dict(inputs=digest("dates-data.json"), policies=policies,
                worst_gap=max(v["gap"] for v in policies.values()),
                source={f: digest(f) for f in ("DATES.md", "dates_fit.py", "dates_opt.py",
                                             "dates_data.py", "av_data.py", "av_opt.py",
                                             "novel_train.py", "resource_opt.py", "downside.py")})


if __name__ == "__main__":
    os.umask(0o077)
    result = train()
    dump(Path("dates-freeze.json"), result)
    print(len(result["policies"]), result["worst_gap"])
