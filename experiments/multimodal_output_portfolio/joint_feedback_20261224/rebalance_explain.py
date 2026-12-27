"""Post hoc decomposition at independent vote margins. Do not refit a controller on transfer data."""
from concurrent.futures import ProcessPoolExecutor
import json
from itertools import product
import math
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np

from audience_transport import Coupling
from audience_utility import SPANS
from av_data import digest, dump
from dates_opt import FEES
from debit import PRICES, UNIT
from rebalance_eval import CORPORA, public_external, key
from rebalance_fit import BODIES
from rebalance_live import Control, freeze
from rebalance_price import RISK, transform, inverse, get, probability
from resource_opt import require

LABELS = ("text", "frame", "energy", "motion", "production", "observation")


def shapley(a, b):
    """Attribute a change of the largest loss to its four components, symmetrically at ties."""
    states = []
    for k in range(16):
        mask = (k >> np.arange(4)) % 2
        states.append(np.where(mask, b, a).max(-1))
    total = []
    for j in range(4):
        v = 0.
        for k in range(16):
            if k & (1 << j):
                continue
            v += (states[k | (1 << j)]-states[k])/(4*math.comb(3, k.bit_count()))
        total.append(v)
    return np.stack(total, -1)


class Decomposition:
    def __init__(self, data, outside):
        self.d = data
        self.outside = outside
        if outside:
            self.parent = np.arange(len(data["w"]))
            self.q = data["w"]
        else:
            law = Coupling(data["votes"], data["w"])
            self.parent = law.parent
            self.q = data["w"][self.parent]*law.means
            self.answers = np.unravel_index(law.index % 216, (6, 6, 6))
        p = probability(data["history"])
        self.p, self.mass = p[self.parent, None], self.q[:, None, None]/12.
        self.mean = float(data["w"] @ p.mean(1))
        self.leaf = data["history"][self.parent, -1]

    def parts(self, exposure, stop):
        d = self.d
        when = np.minimum(stop.stop[d["history"][:, -1], None], np.arange(4))
        obs = FEES[when]
        outputs, cash = [], []
        for seed in range(3):
            out, orders, *_ = exposure.trace(d["prior"][0], d["c"][:, seed], d["q"][:, seed], d["history"])
            i = np.arange(len(out))[:, None]
            outputs.append(out[i, when])
            cash.append((orders @ PRICES).cumsum(1)[i, when]/(16.*UNIT))
        y = d["y"][:, None, None]
        x = np.stack(outputs, 1)
        loss = [((x[..., :216]-y[..., :216])**2).sum(-1)[self.parent]/16.]
        for m, (l, r) in enumerate(SPANS[1:]):
            ref = y[..., l-6*m:r-6-6*m] if self.outside else y[..., l:r-6]
            raw = ((x[..., l:r-6]-ref)**2).mean(-1)/d["scale"][m]
            if self.outside:
                loss.append(raw)
            else:
                z = x[..., r-6:r]
                correct = z[self.parent, :, :, self.answers[m]]
                vote = .5*(1.+(z*z).sum(-1))[self.parent]-correct
                loss.append(.5*(raw[self.parent]+vote))
        fee = np.stack((np.stack(cash, 1), np.broadcast_to(obs[:, None], x.shape[:3])), -1)
        return np.stack(loss, -1), fee[self.parent]/256.

    def score(self, exposure, stop):
        loss, fee = self.parts(exposure, stop)
        y = 1.-loss.sum(-1)/8.-loss.max(-1)/2.-fee.sum(-1)
        m = transform(y, self.p)
        cost = float((self.mass*m).sum())
        return dict(ce=inverse(cost, self.mean), moment=cost, loss=loss, fee=fee, y=y, atoms=m)

    def focus(self, z):
        y, m = z["y"], z["atoms"]
        # Marginal response to an additive perturbation, normalized to expose concentration.
        low, high = RISK
        g = self.mass*((1.-self.p)*np.exp(-low*y)+self.p*np.exp(-high*y))
        weight = g/g.sum()
        distribution = np.bincount(self.parent, weight.sum((1, 2)))
        ordered = np.sort(distribution)[::-1]
        n = len(self.d["w"])
        require(len(ordered) == n and abs(ordered.sum()-1.) < 1.e-10, "influence")
        dominant = np.bincount(z["loss"].argmax(-1).ravel(), weight.ravel(), minlength=4)
        return dict(ce=z["ce"], average=float((self.mass*y).sum()), minimum=float(y.min()),
                    effective=float(1./(distribution @ distribution)), max_weight=float(ordered[0]),
                    top5=float(ordered[:math.ceil(.05*n)].sum()), worst=dominant.tolist(),
                    mean_loss=(self.mass[..., None]*z["loss"]).sum((0, 1, 2)).tolist())

    def explain(self, a, b):
        va, vb = self.score(a, a), self.score(b, b)
        av, bv = va["ce"], vb["ce"]
        swap, back = self.score(b, a)["ce"], self.score(a, b)["ce"]
        allocation = (swap-av+vb["ce"]-back)*.5
        duration = (back-av+vb["ce"]-swap)*.5
        by_loss = -(vb["loss"]-va["loss"])/8.-shapley(va["loss"], vb["loss"])/2.
        changes = np.concatenate((by_loss, va["fee"]-vb["fee"]), -1)
        dy = vb["y"]-va["y"]
        require(abs(changes.sum(-1)-dy).max() < 1.e-10, "local additivity")
        rate = np.zeros_like(dy)
        for a0, p in zip(RISK, (1.-self.p, self.p)):
            ratio = np.divide(np.expm1(-a0*dy), -a0*dy, out=np.ones_like(dy), where=dy != 0.)
            rate -= p*np.exp(-a0*va["y"])*ratio
        price = self.mass*rate*((bv-av)/(vb["moment"]-va["moment"]))
        require(price.min() >= 0., "common signs")
        terms = (price[..., None]*changes).sum((0, 1, 2))
        require(abs(terms.sum()-(bv-av)) < 1.e-8, "aggregate additivity")
        weights = np.bincount(self.leaf, self.q, minlength=16)
        contribution = np.bincount(self.leaf, (self.mass*(vb["atoms"]-va["atoms"])).sum((1, 2)), minlength=16)
        return dict(base=self.focus(va), dynamic=self.focus(vb), delta=bv-av, allocation=allocation,
                    duration=duration, new_date_only=back, new_order_only=swap,
                    attribution=dict(zip(LABELS, terms.tolist())), leaf=weights.tolist(),
                    contributions=contribution.tolist())


def run_one(job):
    stage, body = job
    outside = stage.startswith("rav")
    live = json.loads(Path(f"rebalance-{stage}-live.json").read_bytes())
    data = public_external(ROOT, stage, body, live) if outside else get(ROOT, stage, body)
    book = RULES[body]
    a, b = [Control(book[k]) for k in ("neural", "adaptive")]
    require((a.stop <= b.stop).all(), "paths exist")
    out = Decomposition(data, outside).explain(a, b)
    reference = RESULTS[stage]["models"]
    for label, name in (("base", "neural"), ("dynamic", "adaptive")):
        require(abs(out[label]["ce"]-reference[key(body, name)]["known"]) < 1.e-8, "independent aggregation")
    print(stage, body, out["delta"], flush=True)
    return stage, body, out


def shift(c, t):
    p, q = np.array(c["leaf"]), np.array(t["leaf"])
    a, b = np.array(c["contributions"]), np.array(t["contributions"])
    require(min(p.min(), q.min()) > 0., "overlap")
    mass = float(.5*(q-p) @ (a/p+b/q))
    difference = float(.5*(q+p) @ (b/q-a/p))
    require(abs(b.sum()-a.sum()-mass-difference) < 1.e-10, "leaf accounting")
    return dict(mass=mass, within=difference, calibration=float(a.sum()), outer=float(b.sum()))


def run(root):
    global ROOT, RULES, RESULTS
    ROOT = root
    RULES, RESULTS = freeze(), json.loads(Path("rebalance-results.json").read_bytes())["corpora"]
    data = {k: {} for k in CORPORA}
    with ProcessPoolExecutor(max_workers=4, mp_context=mp.get_context("fork")) as pool:
        for tag, body, result in pool.map(run_one, product(CORPORA, BODIES)):
            data[tag][body] = result
    movement = {b: shift(data["cal"][b], data["outer"][b]) for b in BODIES}
    for rows in data.values():
        for r in rows.values():
            del r["contributions"], r["leaf"]
    return dict(panels=data, shifts=movement, sources={k: digest(k) for k in (
        "rebalance_explain.py", "rebalance_eval.py", "rebalance-results.json", "rebalance-freeze.json")})


if __name__ == "__main__":
    dump(Path("rebalance-explain.json"), run(Path(os.environ["AV_CACHE"])))
