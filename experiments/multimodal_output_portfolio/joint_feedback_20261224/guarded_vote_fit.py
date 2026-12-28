"""Reprice delayed voluntary delivery without allowing the gate to see future inputs."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np
from audience_allocate import tables
from audience_bank import load
from audience_data import read
from audience_transport import Coupling
from audience_utility import classify
from av_data import digest, dump, weights
from av_opt import ETA
from exit_eval import support
from exit_fit import LABELS, dates, keys
from exit_tree import Exit, FEES, POLICY, voluntary
from resource_opt import require
from stable_guard import postpone, schedule_limit, verify_profile


def data(root, stage):
    d = load(root, stage)
    inputs = read(root, stage)
    require(np.array_equal(d["ids"], inputs["ids"]), "record order")
    law = Coupling(inputs["votes"], weights(d["ids"]))
    p = tables(root)
    snap = json.loads(Path("audience-live.json").read_bytes())
    require(all(digest(k) == v for k, v in snap["sources"].items()), "responses")
    models = {}
    for name in LABELS:
        runs = []
        table = schedule_limit(p.get(name))
        for key in keys(name):
            path = root/"audience"/(stage+"-live-"+key+".npz")
            require(snap["panels"][stage]["models"][key]["trace"] == digest(path), "ledger")
            with np.load(path, allow_pickle=False) as z:
                out, ledger = z["out"], z["receipts"]
            terms, score = dates(law, out, ledger, d["y"], d["scale"])
            _, metrics = classify(out, d["y"], d["scale"])
            for j, title in enumerate(("frame", "energy", "motion")):
                score[title] = metrics["physical"][:, :, j]
                score[title+"_brier"] = metrics["brier"][:, :, j]
            a, b, c = verify_profile(out, ledger, d["dist"], d["lookup"][:, 4], table)
            require((b <= c).all() and (a <= b).all(), "protected delivery")
            controls = np.stack([postpone(x) for x in (a, b, c)])
            runs.append((terms, score, controls))
        models[name] = runs
    return law, d["dist"], models


class Protected(Exit):
    def __init__(self, law, history, runs, fee):
        mean = np.mean([z[0] for z in runs], 0)
        super().__init__(law, history, mean, fee)
        self.runs = runs
        # For a chosen intended date s, a forced deadline d delivers at min(d, first_safe(s)).
        shifted = []
        for z, _, controls in runs:
            a = voluntary(z*np.exp(np.arange(4)*(ETA*fee/256.)))
            shifted.append(np.take_along_axis(a, controls[1, law.parent], axis=1))
        self.a = np.mean(shifted, 0)
        require(abs(self.a[:, 3]-self.b).max() < 1.e-11, "no voluntary stop")
        self.b = self.a[:, 3]
        self.low = float(law.w @ np.minimum.reduceat(self.b, law.origin))
        self.high = float(law.w @ np.maximum.reduceat(self.b, law.origin))

    def mixture(self, spec):
        prob = np.zeros(len(POLICY))
        for j, v in support(spec):
            prob[j] = v
        require(abs(prob.sum()-1.) < 1.e-10 and prob.min() >= 0, "policy")
        return self.forecast(prob)


def fit(pair):
    model, fee = pair
    p = Protected(LAW, HISTORY, MODELS[model], fee)
    r = p.fit()
    for label in ("robust", "fixed_robust", "mixed"):
        item = r[label]
        test = LAW.ratio(p.mixture(item), p.b)
        require(item["lower"] <= test["upper"]+1.e-10 and test["value"] <= item["upper"]+1.e-10 and
                test["upper"]-item["lower"] < 2.e-9, "direct price")
        item["evaluated"] = [test["value"], test["upper"]]
    print(model, fee, r["robust"]["policy"], "%.7g" % r["robust"]["gain"][0], flush=True)
    return model, fee, r


def sources():
    return {k: digest(k) for k in ("EXIT_SAFE.md", "guarded_vote_fit.py", "test_stable.py", "stable_guard.py",
            "exit_eval.py", "exit_tree.py", "exit_fit.py", "audience-live.json",
            "audience-cal-bank.json", "audience-allocation.json", "exit-freeze.json")}


def run(root):
    global LAW, HISTORY, MODELS
    LAW, HISTORY, MODELS = data(root, "cal")
    rows = {str(k): {} for k in FEES}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for name, fee, r in pool.map(fit, product(LABELS, FEES)):
            rows[str(fee)][name] = r
    return dict(rows=len(LAW.w), models=rows, sources=sources())


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("stable-freeze.json"), run(Path(os.environ["AV_CACHE"])))
