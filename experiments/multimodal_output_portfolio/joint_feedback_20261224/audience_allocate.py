"""Joint time and modality commitments for a fixed family of scored output vectors."""
from itertools import product
import os
import json
from pathlib import Path
import time
import numpy as np

from audience_bank import environment, load
from audience_utility import deliver, evaluate
from av_data import digest, dump
from dates_opt import Allocation
from resource_opt import require


def tasks():
    for spec in product(("ridge", "lookup"), ("neutral", "fixed", "forward"), ("single", "feedback")):
        yield "_".join(spec), spec


def sources():
    return {k: digest(k) for k in ("AUDIENCE_FIT.md", "audience-train-bank.json", "audience_bank.py",
        "audience_utility.py", "audience_allocate.py", "dates_opt.py", "av_opt.py", "resource_opt.py")}


def solve(root):
    d = load(root, "train")
    rows = {}
    for key, (expert, risk, mode) in tasks():
        start = time.perf_counter()
        model = Allocation(environment(d, expert), "ordinary", risk, "dist", mode)
        seed = None
        if mode == "feedback":
            old = root/"audience"/f"{expert}_{risk}_single.npy"
            seed = np.repeat(np.load(old, allow_pickle=False).reshape(4, 4), [2, 4, 8, 16], 0).ravel()
        result = model.fit(seed)
        x = result.pop("x")
        a = model.increments(x)
        net, loss, cost, metrics = evaluate(d["y"], deliver(d[expert], a), a, d["scale"])
        v, _, q, _, _, check, due = model.value(x)
        error = float(max(abs(v-result["value"]), abs(net-check).max(), abs(cost-due).max(),
                          abs(1.-loss-q.reshape(net.shape+(4,))).max()))
        require(error < 1.e-10 and (model.A @ x-model.B).max() < 1.e-10 and x.min() >= 0., "direct")
        file = root/"audience"/(key+".npy")
        np.save(file, x, allow_pickle=False)
        row = rows[key] = dict(**result, error=error, seconds=time.perf_counter()-start,
                                table=digest(file), upper=result["value"]+result["gap"],
                                budget=(model.w @ cost).tolist(), exact=(model.w @ metrics["exact"]).tolist(),
                                exponential=model.events.value(net, "fixed")[0])
        if mode == "feedback":
            require(row["upper"]+1.e-10 >= rows[key.replace("feedback", "single")]["value"], "inclusion")
        print(key, "%.7f" % v, "%.3g" % result["gap"], result["status"], flush=True)
    return dict(models=rows, sources=sources())


def tables(root):
    record = json.loads(Path("audience-allocation.json").read_bytes())
    require(record["sources"] == sources(), "frozen table")
    out = {}
    for key, (_, _, mode) in tasks():
        path = root/"audience"/(key+".npy")
        require(record["models"][key]["table"] == digest(path), "fixed allocation")
        x = np.load(path, allow_pickle=False).reshape(-1, 4)
        require(x.shape == (4 if mode == "single" else 30, 4), "table")
        out[key] = x
    return out


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("audience-allocation.json"), solve(Path(os.environ["AV_CACHE"])))
