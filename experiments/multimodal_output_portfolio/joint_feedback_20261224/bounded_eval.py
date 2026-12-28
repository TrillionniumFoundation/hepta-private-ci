"""Separate changes to the objective from changes to the actual allocation."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump
from bank_eval import sign_p
from bounded_live import inputs
from bounded_market import BODIES, frozen
from bounded_risk import RATIOS, PRIMARY, curve, ce, compact
from joint_dates import SEEDS
from rebalance_eval import CORPORA
from rebalance_explain import Decomposition
from rebalance_live import Control, freeze
from rebalance_price import Coupling
from resource_opt import require


def score(job):
    stage, body = job
    d = inputs(ROOT, stage, body)
    direct = stage.startswith("rav")
    demo = Decomposition(d, direct)
    law = None if direct else Coupling(d["votes"], d["w"])
    ids, prior = d["ids"], d["w"]
    old = FIRST[body]
    live = PAID["panels"][stage][body]
    methods = list(old.items())+[("new_"+k, v) for k, v in SECOND[body].items()]
    result, individuals = {}, {}
    for label, rule in methods:
        tab = Control(rule)
        if label.startswith("new_"):
            take = np.minimum(tab.stop[d["history"][:, -1], None], np.arange(4))
            require(all(np.array_equal(np.bincount(take.ravel(), minlength=4),
                            live[f"{label[4:]}_{s}"]["served"]) for s in SEEDS), "paid")
        losses, fees = demo.parts(tab, tab)
        y = 1.-losses.sum(-1)/8.-losses.max(-1)/2.-fees.sum(-1)
        target = dict(mean=float((demo.mass*y).sum()), minimum=float(y.min()),
                      by_head=(demo.mass[..., None]*losses).sum((0, 1, 2)).tolist(),
                      fees=(demo.mass[..., None]*fees).sum((0, 1, 2)).tolist(), scores={})
        for ratio in ((None, PRIMARY) if label.startswith("new_") else (None, *RATIOS)):
            tag = str(ratio) if ratio else "exp"
            val, grad, _ = curve(y, demo.p, ratio)
            summary = compact(demo.mass*grad, prior, demo.parent, ratio)
            moment = val.mean((1, 2))
            numeric = float(demo.q @ moment)
            nominal = ce(numeric, demo.mean, ratio)
            if law is None:
                adverse = [nominal]*2
                margin = moment
            else:
                row, _ = law.maximize(moment)
                adverse = [ce(x, demo.mean, ratio) for x in (row["upper"], row["value"])]
                margin = np.add.reduceat(law.means*moment, law.origin)
            summary.update(known=nominal, ce=adverse)
            target["scores"][tag] = summary
            if tag == "exp" and not label.startswith("new_"):
                prev = BENCH[stage]["models"][body+"_"+label]
                require(abs(nominal-prev["known"]) < 1.e-8 and abs(prev["ce"][0]-adverse[0]) < 1.e-8,
                        "original criterion")
            if tag in ("exp", str(PRIMARY)) and label in ("new_adaptive", "neural", "adaptive"):
                person = []
                key = d["history"]
                prob = (key+.5)/np.array([2., 4., 8., 16.])
                for actor in np.unique(ids):
                    take = ids == actor
                    person.append(ce(float(margin[take].mean()), float(prob[take].mean()), ratio))
                individuals[label, tag] = np.array(person)
        result[label] = target
    paired = {}
    if stage != "cal":
        for base in ("neural", "adaptive"):
            for tag in ("exp", str(PRIMARY)):
                delta = individuals["new_adaptive", tag]-individuals[base, tag]
                v, w = [result[k]["scores"][tag] for k in ("new_adaptive", base)]
                wins, losses = int((delta > 1.e-12).sum()), int((delta < -1.e-12).sum())
                paired[base+"_"+tag] = dict(wins=wins, losses=losses, actor=float(delta.mean()),
                     p=sign_p(wins, losses), known=v["known"]-w["known"], adverse=v["ce"][0]-w["ce"][0])
    print(stage, body, flush=True)
    return stage, body, dict(results=result, paired=paired)


def run(root):
    global ROOT, PAID, BENCH, FIRST, SECOND
    ROOT, FIRST, SECOND = root, freeze(), frozen()
    PAID = json.loads(Path("bounded-live.json").read_bytes())
    BENCH = json.loads(Path("rebalance-results.json").read_bytes())["corpora"]
    require(all(digest(k) == v for k, v in PAID["sources"].items()), "execution")
    jobs = [(s, b) for s in ("outer", "cal", "rav0", "rav1") for b in BODIES]
    outputs = {s: {} for s in CORPORA}
    with ProcessPoolExecutor(max_workers=4, mp_context=mp.get_context("fork")) as pool:
        for stage, body, result in pool.map(score, jobs):
            outputs[stage][body] = result
    rows = [entry for g in outputs.values() for b in g.values() for entry in b["paired"].values()]
    require(len(rows) == 24, "multiplicity")
    adj = 0.
    for j, v in enumerate(sorted(rows, key=lambda r: r["p"])):
        adj = max(adj, min(1., (24-j)*v["p"]))
        v["holm"] = adj
    return dict(panels=outputs, sources={k: digest(k) for k in ("bounded-live.json", "bounded_eval.py",
              "bounded_market.py", "bounded_risk.py", "rebalance-results.json", "rebalance_explain.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("bounded-results.json"), run(Path(os.environ["AV_CACHE"])))
