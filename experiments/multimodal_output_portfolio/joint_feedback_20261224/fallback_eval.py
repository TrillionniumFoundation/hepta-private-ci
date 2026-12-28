"""Reprice seven matched delivered portfolios. A separate common-coupling sign bound is reported."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
from pathlib import Path
import os

import numpy as np
from av_data import digest, dump
from bank_eval import sign_p
from bounded_live import inputs
from bounded_market import frozen
from bounded_risk import curve, ce, PRIMARY
from fallback_offer import ARMS, BODIES, HOLDINGS, Reader, load
from joint_dates import SEEDS
from rebalance_eval import CORPORA
from rebalance_explain import Decomposition
from rebalance_live import Control, panel
from rebalance_price import Coupling, probability
from resource_opt import require


def result(d, table, demo, law, reference):
    losses, fees = demo.parts(table, table)
    y = 1.-losses.sum(-1)/8.-losses.max(-1)/2.-fees.sum(-1)
    end = np.minimum(table.stop[d["history"][:, -1], None], np.arange(4))
    hit = []
    for i in range(3):
        out, *_ = table.trace(d["prior"][0], d["c"][:, i], d["q"][:, i], d["history"])
        pred = out[np.arange(len(out))[:, None], end, :216].reshape(-1, 4, 8, 27)
        hit.append(pred.argmax(-1) == d["y"][:, None, :216].reshape(-1, 1, 8, 27).argmax(-1))
    z = np.stack(hit, 1)
    stats = dict(mean=float((demo.mass*y).sum()), minimum=float(y.min()),
                 losses=(demo.mass[..., None]*losses).sum((0, 1, 2)).tolist(),
                 charges=(demo.mass[..., None]*fees).sum((0, 1, 2)).tolist(),
                 char=float(d["w"] @ z.mean((1, 2, 3))), exact=float(d["w"] @ z.all(-1).mean((1, 2))))
    person = {}
    moments = {}
    people = np.unique(d["ids"])
    p = probability(d["history"])
    for k, ratio in (("bounded", PRIMARY), ("exp", None)):
        v = curve(y, demo.p, ratio)[0]
        require(np.isfinite(v).all(), "finite moment")
        values = v.mean((1, 2))
        moments[k] = values
        mean = ce(float(demo.q @ values), demo.mean, ratio)
        if law is not None:
            r, _ = law.maximize(values)
            adverse = [ce(x, demo.mean, ratio) for x in (r["upper"], r["value"])]
            independent = np.add.reduceat(law.means*values, law.origin)
        else:
            adverse, independent = [mean, mean], values
        stats[k] = dict(known=mean, adverse=adverse)
        if reference is not None:
            diff = values-reference[k]
            if law is None:
                a = b = float(demo.q @ diff)
            else:
                a = -law.maximize(-diff)[0]["upper"]
                b = law.maximize(diff)[0]["upper"]
            stats[k]["same_law_loss_delta"] = [a, b]
        person[k] = np.array([ce(float(independent[d["ids"] == j].mean()),
                              float(p[d["ids"] == j].mean()), ratio) for j in people])
    return stats, moments, person


def score(job):
    stage, body = job
    d = inputs(ROOT, stage, body)
    x, ids = panel(ROOT, stage)
    require(np.array_equal(ids, d["ids"]), "ids")
    readers = [Reader(CACHE, body, s) for s in SEEDS]
    direct = stage.startswith("rav")
    law = None if direct else Coupling(d["votes"], d["w"])
    result_set = {}
    bases = {}
    for h in HOLDINGS:
        table = Control(FIT[body][h])
        ledger = PAID["panels"][stage][body]
        end = np.minimum(table.stop[d["history"][:, -1], None], np.arange(4))
        require(all(np.array_equal(np.bincount(end.ravel(), minlength=4), ledger[f"{h}_{s}"]["served_per_arm"])
                    for s in SEEDS), "realized")
        shown = np.array(ledger[f"{h}_{SEEDS[0]}"]["observed"])
        rates = shown/(np.bincount(end.ravel(), minlength=4)[::-1].cumsum()[::-1, None].clip(1))
        result_set[h] = dict(observation_rates=rates.tolist(), models={}, paired={})
        bases[h] = None
    for tag in ARMS:
        c = np.stack([q.trace(tag, x, d["c"][:, i]) for i, q in enumerate(readers)], 1)
        edited = dict(d, c=c)
        demo = Decomposition(edited, direct)
        for h in HOLDINGS:
            row = result_set[h]
            table = Control(FIT[body][h])
            base = bases[h]
            r, vals, person = result(edited, table, demo, law, None if base is None else base[0])
            row["models"][tag] = r
            if tag == "original":
                bases[h] = vals, person
                prev = PREVIOUS[stage][body]["results"]["new_"+h]
                for k, u in (("bounded", "4"), ("exp", "exp")):
                    require(abs(prev["scores"][u]["known"]-r[k]["known"]) < 1.e-8 and
                            abs(prev["scores"][u]["ce"][0]-r[k]["adverse"][0]) < 1.e-8, "prior price")
            else:
                ref = row["models"]["original"]
                require(r["charges"] == ref["charges"], "money unchanged")
                for k in ("bounded", "exp"):
                    z = person[k]-base[1][k]
                    wins, losses = int((z > 1.e-12).sum()), int((z < -1.e-12).sum())
                    row["paired"][tag+"_"+k] = dict(wins=wins, losses=losses, p=sign_p(wins, losses),
                        actor=float(z.mean()), ce=r[k]["known"]-ref[k]["known"],
                        adverse=r[k]["adverse"][0]-ref[k]["adverse"][0])
    print(stage, body, flush=True)
    return stage, body, result_set


def run():
    global ROOT, FIT, CACHE, PAID, PREVIOUS
    ROOT, FIT = Path(os.environ["AV_CACHE"]), frozen()
    CACHE = load(Path(os.environ["EWT_ROOT"]))
    PAID = json.loads(Path("fallback-live.json").read_bytes())
    PREVIOUS = json.loads(Path("bounded-results.json").read_bytes())["panels"]
    require(all(digest(k) == v for k, v in PAID["sources"].items()), "live")
    result_set = {k: {} for k in CORPORA}
    with ProcessPoolExecutor(4, mp_context=mp.get_context("fork")) as pool:
        for stage, b, r in pool.map(score, product(("outer", "cal", "rav0", "rav1"), BODIES)):
            result_set[stage][b] = r
    rows = [z for k, g in result_set.items() if k != "cal" for b in g.values() for h in b.values()
            for z in h["paired"].values()]
    require(len(rows) == 144, "family")
    adj = 0.
    for j, row in enumerate(sorted(rows, key=lambda r: r["p"])):
        adj = max(adj, min(1., row["p"]*(len(rows)-j)))
        row["holm"] = adj
    dump(Path("fallback-results.json"), dict(panels=result_set, family=len(rows), sources={
            k: digest(k) for k in ("bounded-results.json", "fallback-live.json", "fallback_eval.py",
              "rebalance_explain.py", "audience_transport.py", "bounded_risk.py", "fallback_offer.py")}))


if __name__ == "__main__":
    run()
