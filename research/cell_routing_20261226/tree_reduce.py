"""Reduce run measurements with paired aligned-ID resampling."""
from pathlib import Path
import json
import sys
import numpy as np
from suffix_inputs import check, sha, body, SIZES
from tree_panel import LOCALES
from tree_score import PANEL, ARMS, METRICS, load_panel


REPS = 20480
RANK = REPS-(REPS//160)  # ceil(reps * (1 - .05/8)), one-based


def read(root,panel):
    path = Path(root)
    manifest = json.loads((path/"run.json").read_bytes())
    held,_ = load_panel(panel)
    check(manifest["panel"]==PANEL and tuple(manifest["metrics"])==METRICS and
          tuple(manifest["locales"])==LOCALES,"basis")
    scores = {}
    for v in manifest["records"]:
        n,arm = v["size"],v["arm"]
        raw = (path/f"{n}-{arm}.bin").read_bytes()
        check(sha(raw)==v["score_digest"] and (n,arm) not in scores,"score binding")
        s = np.frombuffer(raw,dtype="<f8").reshape(len(held),len(LOCALES),len(METRICS))
        check(np.isfinite(s).all() and np.min(s)>-1e-14 and s[:,:,1].max()<=2 and
              s[:,:,2:].max()<=1,"scores")
        scores[n,arm] = s
    check(list(scores)==[(n,a) for n in SIZES for a in ARMS],"no omitted results")
    return scores,held


def resample(delta,seed):
    rng = np.random.Generator(np.random.PCG64(seed))
    n = len(delta)
    means = np.empty((REPS,2),dtype=np.float64)
    for i in range(0,REPS,128):
        index = rng.integers(0,n,size=(128,n),dtype=np.int64)
        means[i:i+128] = delta[index,:2].mean(axis=1)
    bound = np.sort(means,axis=0)[RANK-1]
    return dict(seed=seed,mean=delta.mean(axis=0).tolist(),upper=bound.tolist(),
                negative=(bound<0).tolist(),draw_means=sha(means.astype("<f8").tobytes()))


def reduce(root,panel):
    scores,held = read(root,panel)
    family = {}
    all_groups = {}
    locales = {}
    for train_lang,j,columns in (("seen",0,slice(0,3)),("unseen",2,slice(3,6))):
        for scenario,k,mask in (("represented",0,~held),("withheld",1,held)):
            tag = train_lang+"_"+scenario
            panel_scores = {(n,a):s[mask,columns,:].mean(axis=1) for (n,a),s in scores.items()}
            paired = panel_scores[8192,"joint8"]-panel_scores[8192,"topdown"]
            family[tag] = dict(ids=len(paired),**resample(paired,528630+j+k))
            all_groups[tag] = {}
            for arm in ARMS:
                curve = np.asarray([panel_scores[n,arm].mean(axis=0) for n in SIZES])
                all_groups[tag][arm] = dict(curve=curve.tolist(),
                      decreases=(np.diff(curve[:,:2],axis=0)<0).tolist())
    for j,lang in enumerate(LOCALES):
        locales[lang] = {a:[scores[n,a][:,j].mean(axis=0).tolist() for n in SIZES] for a in ARMS}
    count = sum(sum(row["negative"]) for row in family.values())
    return dict(primary="joint8_minus_topdown",n_pass=count,pass_all=(count==8),
                all_groups=all_groups,locales=locales,metrics=METRICS,sizes=SIZES,
                panel=PANEL,run=sha((Path(root)/"run.json").read_bytes()),
                resampling=dict(rounds=REPS,rank_one_based=RANK),contrasts=family,
                production=False,settlement=False,independent_operators=False)


if __name__=="__main__":
    sys.stdout.buffer.write(body(reduce(*sys.argv[1:])))
