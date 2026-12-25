"""Compare neural training and paired inference separately at the same physical prices."""
from itertools import product
import os
import sys
from pathlib import Path

import numpy as np
from scipy.special import logsumexp
from av_data import digest, dump, identity, weights
from bank_eval import sign_p
from exchange import ARMS, RISKS
from exchange_fit import SEEDS
from exchange_live import choices, sources, NAMES
from filtered_eval import summaries, table as earlier
from resource_opt import require
from syntax_data import BODIES
from verify_ewt import read


def load(root, stage):
    info = read(f"exchange-{stage}-live.json")
    require(info["names"] == list(NAMES) and info["sources"] == sources(stage), "delivery sources")
    samples = None
    merged, attribution = {}, {}
    for body, arm, risk in product(BODIES, ARMS, RISKS):
        key = f"{body}_{arm}_{risk}"
        runs = []
        for seed in SEEDS:
            name = f"{key}_{seed}"
            with np.load(root/"exchanges"/f"{stage}-{name}.npz", allow_pickle=False) as z:
                pack = dict(z)
            require(identity(pack) == info["results"][name]["arrays"], "ledger")
            ids, preference = pack.pop("ids"), pack.pop("preference")
            if samples is None:
                samples = ids, preference
            require(np.array_equal(ids, samples[0]) and np.array_equal(preference, samples[1]), "same rows")
            runs.append(pack)
        for mode in choices(arm):
            raw = np.stack([unit[mode] for unit in runs])
            z = raw.mean(0)
            z[:, 7] = logsumexp(raw[:, :, 7], axis=0)-np.log(len(runs))
            merged[key+("_off" if mode == "off" else "")] = z
        if arm != "schedule":
            effect = np.mean([unit["effect"] for unit in runs], 0)
            w = weights(ids)
            gap = w @ effect[:, 0]
            value = (w @ effect[:, 1:]).reshape(4, 4)
            active, moved = w @ np.mean([unit["activity"] for unit in runs], 0)
            improve = merged[key+"_off"][:, 6]-merged[key][:, 6]
            require(np.max(np.abs(improve+effect[:, 0]-effect[:, 1:].sum(1))) < 1.e-8, "alignment")
            attribution[key] = dict(linear=value.sum(), penalty=gap, contribution=value.tolist(),
                                 improvement=w @ improve, changed=active, turnover=moved)
    return merged, *samples, attribution


def pair(a, b, scores, people):
    r = people[a][:, 0]-people[b][:, 0]
    wins = int((r > 1.e-12).sum())
    losses = int((r < -1.e-12).sum())
    return dict(candidate=a, reference=b, above=wins, below=losses, p=sign_p(wins, losses),
                average=float(r.mean()), low=float(r.min()), high=float(r.max()),
                pooled={k: scores[a][k]-scores[b][k] for k in ("ce", "exp_ce", "return", "nll",
                   "image", "energy", "motion", "cost", "exact_hit", "mixed_hit")})


def contrasts():
    for body, risk in product(BODIES, RISKS):
        for arm in ("exchange", "free"):
            a = f"{body}_{arm}_{risk}"
            yield a, a+"_off"
            yield a, f"{body}_schedule_{risk}"
        for arm in ARMS:
            yield f"{body}_{arm}_{risk}", f"{body}_adaptive"
    for body, arm in product(BODIES, ARMS):
        yield f"{body}_{arm}_risk", f"{body}_{arm}_mean"
    for arm, risk in product(ARMS, RISKS):
        for alt in ("leak", "gru"):
            yield f"centered_{arm}_{risk}", f"{alt}_{arm}_{risk}"


def run(root, stage):
    data, ids, p, analysis = load(root, stage)
    old, refs, pref = earlier(root, stage)
    require(np.array_equal(ids, refs) and np.array_equal(p, pref), "aligned")
    for b in BODIES:
        data[b+"_adaptive"] = old[b+"_adaptive"]
    scores, people = {}, {}
    for k, z in data.items():
        scores[k], people[k] = summaries(z, ids, p)
    relationships = {}
    for arm in ARMS:
        for metric in ("ce", "return", "exp_ce", "nll"):
            a, b, c, d = [scores[f"{body}_{arm}_{risk}"][metric] for body, risk in
                           product(("leak", "centered"), RISKS)]
            relationships[arm+"_"+metric] = dict(ba=b-a, dc=d-c, db=d-b, interaction=(d-c)-(b-a))
    for key in scores:
        s = scores[key]
        print(key, *(round(s[k], 7) for k in ("ce", "return", "nll", "buy_text", "buy_image", "buy_energy",
                                            "buy_motion")))
    names = ["exchange_eval.py", "filtered_eval.py", f"exchange-{stage}-live.json",
             f"filtered-{stage}-live.json", "bank_eval.py", "rebalance_eval.py"]
    return dict(stage=stage, n=len(ids), speakers=len(np.unique(ids)), scores=scores, attribution=analysis,
                comparisons=[pair(a, b, scores, people) for a, b in contrasts()], interactions=relationships,
                sources={k: digest(k) for k in names})


if __name__ == "__main__":
    stage = sys.argv[1]
    require(stage in ("dev", "test"), "stage")
    dump(Path(f"exchange-{stage}-scores.json"), run(Path(os.environ["GRID_ROOT"]), stage))
