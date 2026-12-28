"""Evaluation after locking the candidate screen and all reset fits."""
from itertools import combinations
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import stamp
from ..graph import labels
from ..model import BYTES, check
from ..scoring import metrics,predict
from .fit import HERE, LAYOUTS, SEEDS, apply, candidates, choose, reorder, signatures


def ranks(x):
    x = np.asarray(x)
    return 1+(x[:,None]>x[None,:]).sum(axis=1)+.5*((x[:,None]==x[None,:]).sum(axis=1)-1)


def rho(x,y):
    a,b = ranks(x),ranks(y)
    ac,bc = a-a.mean(),b-b.mean()
    denom = np.linalg.norm(ac)*np.linalg.norm(bc)
    check(denom>0,"constant risks")
    return float(np.clip((ac@bc)/denom,-1.,1.))


def agreement(rows):
    return [rho(a,b) for a,b in combinations(rows,2)]


def pairings(trials,choice):
    # Every column describes mean losses over seeds. The candidate mean
    # is a uniform random selection's risk, never an ensemble prediction.
    cells = trials.mean(axis=0)
    primary = cells[choice]
    mean = cells[:8].mean(axis=0)
    names = ["numeric","mean","parallel","mlp","numeric_minus_mean"]
    diffs = np.stack([primary-cells[0],primary-mean,primary-cells[8],
                      primary-cells[9],cells[0]-mean],axis=1)
    rng = np.random.default_rng(2412826)
    n = len(diffs)
    boot = np.empty((4000,len(names),2))
    for j in range(0,len(boot),32):
        sample = rng.integers(0,n,(32,n))
        counts = np.stack([np.bincount(v,minlength=n) for v in sample])
        boot[j:j+32] = (counts@diffs.reshape(n,-1)).reshape(32,len(names),2)/n
    result = {}
    for j,name in enumerate(names):
        result[name] = {k:[float(diffs[:,j,i].mean()),*np.quantile(boot[:,j,i],[.025,.975]).tolist()]
                        for i,k in enumerate(("brier","hit"))}
    return result


def predict_fit(data,archive,frozen,tag,graph=None,parallel=False):
    p = {key[len(tag)+1:]:v for key,v in archive.items() if key.startswith(tag+"_")}
    check(stamp(p)==frozen["all_fits"][tag]["weights"],"wrong parameters")
    q,t = predict(data.x,p,graph,parallel)
    rows,scores = metrics(data,q)
    return rows,scores,t


def evaluate_layout(data,models,frozen,layout,mlp):
    graphs = candidates()
    record = frozen["panels"][layout]
    a = np.array(record["holdout"])
    chosen = record["selected"]
    check(chosen==choose(a),"choice changed")
    other = frozen["panels"][LAYOUTS[1-LAYOUTS.index(layout)]]["selected"]
    times,summary,all_rows = {},[],[]
    for seed in SEEDS:
        rows = []
        observed = []
        for i,g in enumerate([*graphs,graphs[chosen]]):
            tag = f"{layout}_b_{seed}_{i}"
            values,scores,times[tag] = predict_fit(data,models,frozen,tag,g,i==8)
            rows.append(values)
            observed.append(scores)
        rows.append(mlp[seed][0])
        observed.append(mlp[seed][1])
        all_rows.append(rows)
        summary.append(observed)
    arrays = np.asarray(all_rows)
    test = arrays[:,:8,:,0].mean(axis=2)
    pooled = test.mean(axis=0)
    ranks_b = ranks(pooled)
    comparisons = pairings(arrays,chosen)
    cols = [str(j) for j in range(8)]+["parallel","mlp"]
    aggregate = {}
    for i,k in enumerate(cols):
        aggregate[k] = {name:float(np.mean([v[i][name] for v in summary]))
                        for name in ("brier","hit","balanced")}
        aggregate[k]["per_seed"] = [v[i]["brier"] for v in summary]
    mlp_loss = aggregate["mlp"]["brier"]
    possible = (pooled<=min(mlp_loss,pooled[0])-.001)
    return dict(selected=chosen,selected_rank=float(ranks_b[chosen]),
                alternative_selected=other,alternative_rank=float(ranks_b[other]),
                rank_agreement=rho(a.mean(axis=0),pooled),
                train_seed_agreement=agreement(a),test_seed_agreement=agreement(test),
                per_seed_overlap=[rho(x,y) for x,y in zip(a,test,strict=True)],
                test_ranks=ranks_b.tolist(),scores=aggregate,candidate_mean=float(pooled.mean()),
                hindsight_wins=np.flatnonzero(possible).tolist(),paired=comparisons),times


def claims(panels):
    primary = panels["stride"]
    tests = {k:primary["paired"][k]["brier"][0]<=-.001
             for k in ("numeric","mean","parallel","mlp")}
    tests.update(ranking=primary["rank_agreement"]>0,
                 shuffled=panels["shuffle"]["paired"]["mean"]["brier"][0]<=-.001)
    return tests


def evaluate(repo,folder):
    folder = Path(folder)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(frozen["program"]==signatures() and frozen["order"]==[labels(g) for g in candidates()],
          "training program or graph change")
    with np.load(folder/"selection.npz",allow_pickle=False) as arrays:
        models = {k:arrays[k] for k in arrays.files}
    check(stamp(models)==frozen["stamp"],"model mismatch")
    start = perf_counter()
    data = load(repo,"test")
    times = dict(read=perf_counter()-start)
    check(not np.intersect1d(models["histories"],data.histories).size,"history overlap")
    mlp = {}
    for seed in SEEDS:
        tag = f"mlp_b_{seed}"
        mlp[seed] = predict_fit(data,models,frozen,tag)
        times[tag] = mlp[seed][-1]
    panels = {}
    for layout in LAYOUTS:
        if layout=="shuffle":
            apply(data,reorder())
        panel,elapsed = evaluate_layout(data,models,frozen,layout,mlp)
        panels[layout] = panel
        times.update(elapsed)
    cross = rho(*[[panels[k]["scores"][str(i)]["brier"] for i in range(8)] for k in LAYOUTS])
    tests = claims(panels)
    times["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"test.json").write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(inputs=data.meta,parameters=frozen["stamp"],panels=panels,cross_layout=cross,
                bytes_per_graph=len(data.x)*BYTES,tests=tests,passed=all(tests.values()))


if __name__=="__main__":
    print(json.dumps(evaluate(sys.argv[1],sys.argv[2]),sort_keys=True,indent=1,allow_nan=False))
