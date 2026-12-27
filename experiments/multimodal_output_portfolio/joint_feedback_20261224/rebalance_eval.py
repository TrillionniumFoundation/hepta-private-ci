"""Price delivered outputs under a fixed evaluator clock and one coupling per original performance."""
from concurrent.futures import ProcessPoolExecutor
import json
import math
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from scipy.special import logsumexp

from audience_bank import load
from audience_transport import Coupling
from av_data import digest, dump, weights
from av_opt import ETA
from bank_eval import sign_p
from dates_opt import FEES
from debit import UNIT, PRICES
from exit_fit import dates as atomize
from joint_dates import SEEDS
from native_debit import ELF
from rav_metric import measure
from rav_reader import load as external
from rebalance_fit import BODIES, METHODS
from rebalance_live import Control, freeze
from rebalance_price import Market, RISK, get, inverse, probability
from rebalance_stream import generate
from resource_opt import require

CORPORA = ("cal", "outer", "rav0", "rav1")


def key(body, tag):
    return body+"_"+tag


def pairs():
    for body in BODIES:
        for name in ("neural", "shared", "initial", "constant"):
            yield key(body, "adaptive"), key(body, name)
    yield "centered_adaptive", "leak_adaptive"


def public_external(root, stage, body, live):
    raw, _ = external(Path(os.environ["RAV_ROOT"]))
    ix = raw["t"] == int(stage[-1])
    c, q, h = [], [], []
    for seed in SEEDS:
        name = generate(body, seed)
        file = root/"rebalance"/f"{stage}-{name}.npz"
        require(digest(file) == live["models"][name]["proposals"], "external trajectories")
        with np.load(file, allow_pickle=False) as z:
            c.append(z["proposals"])
            q.append(z["amounts"])
            h.append(z["history"])
    require(all(np.array_equal(i, h[0]) for i in h), "information")
    d = load(root, "train")
    # The deployed prior uses all original training speakers. No external labels enter it.
    from audience_bank import forecasters
    from audience_data import read
    initial = forecasters(read(root, "train"))[0]
    prior = np.broadcast_to(initial, (ix.sum(), 378))
    actors = raw["ids"][ix]
    require(len(h[0]) == len(actors), "external IDs")
    return dict(history=h[0], y=raw["y"][ix], prior=prior, c=np.stack(c, 1), q=np.stack(q, 1),
                scale=d["scale"], ids=actors, w=weights(actors))


def criterion(y, p, w, law):
    """Each index refers to one trajectory or one joint vote cell for a trajectory."""
    r, s = RISK
    mean = float(w @ p.mean(1))
    idx = np.arange(len(w)) if law is None else law.parent
    x = p[idx, None, :]
    part = np.logaddexp(np.log1p(-x)-math.log(r)-r*y, np.log(x)-math.log(s)-s*y)
    logs = logsumexp(part, axis=(1, 2))-math.log(y.shape[1]*4)
    if law is not None:
        require(logs.max() < 650., "transport price scale")
        moment = np.exp(logs)
        bound, _ = law.maximize(moment)
        values = np.add.reduceat(moment*law.means, law.origin)
        low = inverse(bound["upper"], mean)
        high = inverse(bound["value"], mean)
        return dict(ce=[low, high], known=inverse(float(w @ values), mean),
                    gap=bound["gap"], p=mean), moment, np.log(values)
    ce = log_inverse(logsumexp(logs+np.log(w)), mean)
    return dict(ce=[ce, ce], known=ce, gap=0., p=mean), None, logs


def log_inverse(cost, high):
    a, b = RISK
    def difference(y):
        return np.logaddexp(math.log((1.-high)/a)-a*y, math.log(high/b)-b*y)-cost
    hi = 1.+(abs(cost)+10.)/a
    return float(brentq(difference, -hi, hi, xtol=1.e-13))


def one(data, law, rule, live, body, tag):
    metrics, values, history = [], [], data["history"]
    n = len(history)
    table = Control(rule)
    for i, seed in enumerate(SEEDS):
        c, q = data["c"][:, i], data["q"][:, i]
        out, amount, _, when, _ = table.trace(data["prior"][0], c, q, history)
        rec = live["models"][generate(body, seed)]["plans"][tag]
        require(np.array_equal(np.bincount(when.ravel(), minlength=4), rec["deliveries"]), "delivery")
        posted = 16*UNIT-(amount @ PRICES).cumsum(1)-(FEES*UNIT).astype(np.int64)
        receipts = np.concatenate((amount, posted[:, :, None]), 2)
        if law is None:
            f = measure(out, receipts, data["y"], data["scale"])
            net = f.pop("value")
        else:
            cost, f = atomize(law, out, receipts, data["y"], data["scale"])
            net = -np.log(cost)/ETA
        arrived = when if law is None else when[law.parent]
        values.append(np.take_along_axis(net, arrived, axis=1))
        metrics.append({k: np.take_along_axis(v, when, axis=1) for k, v in f.items()})
    p = probability(history)
    w = data["w"]
    scores = {k: float(w @ np.mean([z[k] for z in metrics], axis=(0, 2))) for k in metrics[0]}
    y = np.stack(values, axis=1)
    result, price, logs = criterion(y, p, w, law)
    actors = []
    for actor in np.unique(data["ids"]):
        use = actor == data["ids"]
        actors.append(log_inverse(logsumexp(logs[use])-math.log(int(use.sum())), float(p[use].mean())))
    return dict(**result, **scores, saved=float(1.5-w @ when.mean(1)),
                windows=float(w @ np.array([4, 5, 6, 8])[when].mean(1))), price, np.asarray(actors)


def score(stage):
    live = json.loads(Path(f"rebalance-{stage}-live.json").read_bytes())
    require(all(digest(k) == v for k, v in live["sources"].items()) and live["stage"] == stage
            and live["elf"] == ELF, "receipts")
    results, prices, actors = {}, {}, {}
    reference = None
    for body in BODIES:
        if stage.startswith("rav"):
            data, law = public_external(ROOT, stage, body, live), None
        else:
            data = get(ROOT, stage, body)
            law = Coupling(data["votes"], data["w"])
        if reference is not None:
            require(all(np.array_equal(reference[k], data[k]) for k in reference), "common data")
        reference = {k: data[k] for k in ("ids", "w", "y", "history", "prior")}
        require(np.max(np.ptp(data["prior"], axis=0)) < 1.e-12, "common starting draft")
        for tag, spec in RULES[body].items():
            name = key(body, tag)
            r, prices[name], actors[name] = one(data, law, spec, live, body, tag)
            if stage == "cal":
                m = Market(data, tag == "constant")
                table = Control(spec).table
                bound = m.value(table)[2]
                require(abs(bound["upper"]-spec["upper"]) < 1.e-9, "continuous calibration")
                if tag != "constant":
                    r["rounding"] = r["ce"][0]-spec["ce"][0]
            results[name] = r
            print(stage, name, round(r["ce"][0], 8), flush=True)
    differences = {}
    for left, right in pairs():
        a, b = results[left], results[right]
        delta = actors[left]-actors[right]
        wins, losses = int((delta > 1.e-12).sum()), int((delta < -1.e-12).sum())
        row = dict(ce=[a["ce"][0]-b["ce"][1], a["ce"][1]-b["ce"][0]],
                   known=a["known"]-b["known"], wins=wins, losses=losses, actor=float(delta.mean()))
        if stage != "cal":
            row["p"] = sign_p(wins, losses)
        if law is not None:
            # Positive is favorable to the first policy. Both prices use the same realized triple.
            z = prices[right]-prices[left]
            first, last = [law.maximize(v)[0] for v in (-z, z)]
            row["loss_improvement"] = [-first["upper"], law.expected(z), last["upper"]]
            row["transport"] = max(first["gap"], last["gap"])
        differences[left+"__"+right] = row
    return stage, dict(models=results, differences=differences, n=live["n"], actors=live["actors"])


def run(root):
    global ROOT, RULES
    ROOT = root
    RULES = freeze()
    with ProcessPoolExecutor(max_workers=4, mp_context=mp.get_context("fork")) as pool:
        out = dict(pool.map(score, CORPORA))
    rows = [d for k in CORPORA[1:] for d in out[k]["differences"].values()]
    require(len(rows) == 27, "comparison family")
    adjusted = 0.
    for i, r in enumerate(sorted(rows, key=lambda v: v["p"])):
        adjusted = max(adjusted, min(1., (len(rows)-i)*r["p"]))
        r["holm"] = adjusted
    return dict(corpora=out, sources={k: digest(k) for k in ("rebalance_eval.py", "rebalance_live.py",
                "rebalance-freeze.json", "rav_metric.py", "exit_fit.py", "bank_eval.py",
                *(f"rebalance-{s}-live.json" for s in CORPORA))})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("rebalance-results.json"), run(Path(os.environ["AV_CACHE"])))
