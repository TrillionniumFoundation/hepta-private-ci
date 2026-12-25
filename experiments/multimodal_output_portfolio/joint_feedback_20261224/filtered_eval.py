"""Reprice complete policies under both risks and a common calendar with speaker replication."""
from pathlib import Path
import os
import sys
import numpy as np
from scipy.special import logsumexp
from av_data import digest, dump, identity, weights
from bank_eval import sign_p
from bounded_risk import ce, PRIMARY
from filtered_live import manifest, NAMES, ALL
from rebalance_eval import log_inverse
from resource_opt import require
from spoken_risk import radius
from verify_ewt import read

METRICS = ("ce", "exp_ce", "return", "nll", "exact_hit", "mixed_hit")


def table(root, stage):
    info = read(f"filtered-{stage}-live.json")
    require(info["sources"] == manifest(stage) and info["names"] == list(NAMES), "live sources")
    book, point = {}, None
    for b in ALL:
        with np.load(root/"structured"/f"orders-{stage}-{b}.npz", allow_pickle=False) as z:
            pack = {k: z[k] for k in z.files if k != "fingerprint"}
            require(info["plans"][b]["arrays"] == identity(pack) == str(z["fingerprint"]), "record")
        ids, p = pack.pop("ids"), pack.pop("preference")
        if point is None:
            point = (ids, p)
        require(np.array_equal(p, point[1]) and np.array_equal(ids, point[0]) and
                len(ids) == info["n"] and set(pack) == set(info["plans"][b]["controls"]), "paired")
        book.update({b+"_"+k: row for k, row in pack.items()})
    return book, *point


def score(z, p, w):
    raw = dict(zip(NAMES, (w @ z).tolist()))
    log = float(logsumexp(np.log(w)+z[:, 7]))
    high = float(w @ p)
    return {**raw, "exp_log": log, "ce": ce(raw["bounded"], high, PRIMARY),
            "exp_ce": log_inverse(log, high), "return": -raw["negative_return"],
            "worst_return": -float(z[:, 5].max()), "preference": high,
            "tail_share": float(np.exp(np.max(np.log(w)+z[:, 7])-log))}


def summaries(x, ids, p):
    subjects = np.unique(ids)
    people = []
    for i in subjects:
        select = ids == i
        r = score(x[select], p[select], np.ones(select.sum())/select.sum())
        people.append([r[k] for k in METRICS])
    return score(x, p, weights(ids)), np.array(people)


def compare(a, b, scores, people, book, ids):
    result = {}
    for i, key in enumerate(METRICS):
        d = people[a][:, i]-people[b][:, i]
        above, below = int((d > 1.e-12).sum()), int((d < -1.e-12).sum())
        result[key] = dict(pooled=scores[a][key]-scores[b][key], mean=float(d.mean()), worst=float(d.min()),
                           best=float(d.max()), above=above, below=below, p=sign_p(above, below))
    dx = book[a][:, :7]-book[b][:, :7]
    person = np.stack([dx[ids == i].mean(0) for i in np.unique(ids)])
    mean = person.mean(0)
    out = {}
    for key, d in (("recording", dx), ("speaker", person)):
        out[key] = {k: radius(v, r) for k, v, r in zip(NAMES[:7], mean, d.max(0), strict=True)}
    require(result["ce"]["pooled"]*mean[-1] < 1.e-13, "order")
    return dict(candidate=a, reference=b, paired=result, stress=out)


def contrasts():
    pairs = []
    for body in ("centered", "leak", "gru"):
        for label in ("initial", "shared", "neutral"):
            pairs.append((body+"_adaptive", body+"_"+label))
        for rival in ("static_retain", "static_reader", "static_adaptive", "latest_adaptive"):
            pairs.append((body+"_adaptive", rival))
    pairs += [("centered_adaptive", b+"_adaptive") for b in ("leak", "gru")]
    return pairs


def run(root, stage):
    book, ids, p = table(root, stage)
    scores, people = {}, {}
    for key, x in book.items():
        scores[key], people[key] = summaries(x, ids, p)
        v = scores[key]
        print(key, *(round(v[k], 7) for k in ("ce", "exp_ce", "return", "text", "image", "energy",
                     "motion", "buy_text", "buy_image", "buy_energy", "buy_motion")))
    pairs = [compare(a, b, scores, people, book, ids) for a, b in contrasts()]
    return dict(n=len(p), people=len(np.unique(ids)), models=scores, pairs=pairs, stage=stage, sources={
            k: digest(k) for k in ("filtered_eval.py", "spoken_risk.py", "bank_eval.py", "rebalance_eval.py",
                                   f"filtered-{stage}-live.json")})


if __name__ == "__main__":
    phase = sys.argv[1]
    require(phase in ("dev", "test"), "stage")
    dump(Path(f"filtered-{phase}-scores.json"), run(Path(os.environ["GRID_ROOT"]), phase))
