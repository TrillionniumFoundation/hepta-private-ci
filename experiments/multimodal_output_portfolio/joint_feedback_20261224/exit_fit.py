"""Freeze stopping decisions on the eight calibration performers before outer replay."""
from concurrent.futures import ProcessPoolExecutor
import json
from itertools import product
import multiprocessing as mp
import os
from pathlib import Path
import time

import numpy as np
from audience_bank import load
from audience_coupling import moment
from audience_data import read
from audience_transport import Coupling
from audience_utility import SPANS, classify
from av_data import digest, dump, weights
from av_opt import ETA
from dates_opt import FEES as OBS
from debit import PRICES, UNIT
from exit_tree import Exit, FEES, POLICY
from joint_dates import SEEDS
from resource_opt import require

LABELS = ("leak_fixed", "leak_forward", "roll_forward", "local_fixed", "local_forward",
          "lookup_forward_feedback")


def keys(model):
    return [model] if model.startswith("lookup") else [f"{model}_{seed}" for seed in SEEDS]


def dates(law, out, ledger, y, scale):
    loss, metrics = classify(out, y, scale)
    u = (ledger[:, :, :4] @ PRICES).cumsum(1)/(16.*UNIT)
    base = (OBS+u)/256.
    i = law.parent
    atoms = np.unravel_index(law.index % 216, (6, 6, 6))
    parts = [loss[i, :, 0]]
    for m, (_, r) in enumerate(SPANS[1:]):
        prob = out[:, :, r-6:r]
        err = .5*(1.+(prob**2).sum(2))[i]-prob[i, :, atoms[m]]
        parts.append(.5*(metrics["physical"][i, :, m]/scale[m]+err))
    value = 1.-sum(parts)/8.-np.maximum.reduce(parts)/2.-base[i]
    z = np.exp(-ETA*value)
    require(abs(z.mean(1)-law.select(moment(out, ledger, y, scale))).max() < 1.e-11,
            "common vote on all dates")
    info = dict(exact=metrics["exact"], characters=metrics["characters"], cost=base,
                production=u, observation=OBS[None, :]+0.*u, hit=metrics["hit"].mean(2),
                brier=metrics["brier"].mean(2))
    return z, info


def panel(root, stage):
    d = load(root, stage)
    data = read(root, stage)
    require(np.array_equal(d["ids"], data["ids"]), "speaker order")
    law = Coupling(data["votes"], weights(d["ids"]))
    snap = json.loads(Path("audience-live.json").read_bytes())
    require(all(digest(k) == v for k, v in snap["sources"].items()), "policy traces")
    records = snap["panels"][stage]["models"]
    costs, info = {}, {}
    for model in LABELS:
        c, scores = [], []
        for key in keys(model):
            path = root/"audience"/(stage+"-live-"+key+".npz")
            require(digest(path) == records[key]["trace"], "executed content")
            with np.load(path, allow_pickle=False) as z:
                m, result = dates(law, z["out"], z["receipts"], d["y"], d["scale"])
            c.append(m)
            scores.append(result)
        costs[model] = np.mean(c, 0)
        info[model] = {k: np.mean([v[k] for v in scores], 0) for k in scores[0]}
    return law, d["dist"], costs, info


def calculate(pair):
    name, fee = pair
    start = time.perf_counter()
    p = Exit(LAW, HISTORY, COSTS[name], fee)
    result = p.fit()
    for key in ("robust", "fixed_robust", "mixed"):
        item = result[key]
        x = np.zeros(len(POLICY))
        for j, v in item.get("support", [(item.get("policy"), 1.)]):
            x[j] = v
        independent = LAW.ratio(p.forecast(x), p.b)
        require(item["lower"] <= independent["upper"]+1.e-10 and
                independent["value"] <= item["upper"]+1.e-10 and
                independent["upper"]-item["lower"] < 2.e-9, "direct ratio")
        item["evaluated"] = [independent["value"], independent["upper"]]
    print(name, fee, result["robust"]["policy"], len(result["mixed"]["support"]),
          "%.7g" % result["mixed"]["gain"][0], round(time.perf_counter()-start, 2), flush=True)
    return name, fee, result


def sources():
    return {k: digest(k) for k in ("EXIT.md", "exit_tree.py", "test_exit.py", "exit_fit.py",
            "audience-cal-bank.json", "audience-live.json", "audience_coupling.py", "audience_transport.py",
            "audience_utility.py", "audience_bank.py")}


def run(root):
    global LAW, HISTORY, COSTS
    LAW, HISTORY, COSTS, _ = panel(root, "cal")
    result = {str(k): {} for k in FEES}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for name, fee, row in pool.map(calculate, product(LABELS, FEES)):
            result[str(fee)][name] = row
    return dict(rows=len(LAW.w), cells=len(LAW.index), sources=sources(), models=result,
                policies=len(POLICY), nodes=np.bincount(HISTORY[:, 2], minlength=8).tolist())


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("exit-freeze.json"), run(Path(os.environ["AV_CACHE"])))
