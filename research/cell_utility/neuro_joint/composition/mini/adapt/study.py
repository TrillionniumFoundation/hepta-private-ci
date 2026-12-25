"""Compare source-weight adaptation with a local one-trial-per-task budget."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..horizon.cuts import actions,contexts,prefix,read,reveal
from ..source import DOMAINS, WORDS, archive, check, split
from ..study import collapse
from ..suffix.study import novelty,subset
from .weights import Donors, Policy, estimate
from .wire import Local,pack,unpack


BUDGETS = (0,1,2,4,8,16)
SEEDS = tuple(range(2412640,2412656))
NAMES = ("unlabeled","prior_only","current","equal","marginal","phase","copy","uniform",
         "labeled","local","local_marginal","half","fixed","equal_labeled")


def collect(repo,d,disclose):
    keys,episodes = archive(repo,d)
    ids = split(keys)[0]
    captured = {}
    for key in ids:
        for t in range(4):
            stream = actions(episodes[key,t])
            features = prefix(stream,5)
            if features is not None:
                captured[key,t] = (contexts(features),reveal(stream) if disclose else None)
    return ids,captured


def supplier(repo,d):
    _,rows = collect(repo,d,True)
    inputs,y = zip(*rows.values(),strict=True)
    frame = pack(Local(inputs,np.asarray(y)))
    reconstructed,price = unpack(frame)
    check(Counter(zip(inputs,y,strict=True))==
          Counter(zip(reconstructed.inputs,reconstructed.paths,strict=True)),"donor reconstruction")
    return reconstructed,price


def selection(d,ids,seed):
    rng = np.random.default_rng([seed,DOMAINS.index(d)])
    check(len(set(ids))==len(ids)>=16,"too few target tasks")
    chosen = rng.permutation(len(ids))[:16]
    return [(ids[j],int(rng.integers(4))) for j in chosen]


def prepare(repo,d,donors):
    identities,prefixes = collect(repo,d,False)
    check(all(pair[1] is None for pair in prefixes.values()),"calibration label leakage")
    blind = {}
    for seed in SEEDS:
        roster = selection(d,identities,seed)
        for m in BUDGETS:
            eligible = tuple(key for key in roster[:m] if key in prefixes)
            x = tuple(prefixes[i][0] for i in eligible)
            blind[seed,m] = eligible,x,estimate(donors.likelihoods(x))
    # Only the local labeled control can now receive the later three actions.
    again,all_rows = collect(repo,d,True)
    check(identities==again,"changed calibration roster")
    learned = {}
    for token,(ids,x,w) in blind.items():
        check(x==tuple(all_rows[i][0] for i in ids),"later event changed calibration prefix")
        y = np.array([all_rows[i][1] for i in ids],dtype=int)
        learned[token] = Policy.calibrate(donors,x,y,w)
    return set(identities),learned


def summarize_weights(learned):
    result = {}
    for m in BUDGETS:
        rows = [learned[s,m] for s in SEEDS]
        def summary(attribute):
            x = np.array([getattr(p,attribute) for p in rows])
            return dict(mean=float(x.mean()),low=float(x.min()),high=float(x.max()),
                        zero=int((x==0.).sum()),one=int((x==1.).sum()))
        result[str(m)] = {name:summary(name) for name in ("count","prior","alpha","control")}
    return result


def digest(forecasts):
    log = sha256()
    for name in NAMES:
        log.update(forecasts[name].astype("<f8",copy=False).tobytes())
    return log.hexdigest()


def evaluate(forecasts,y):
    rows = []
    for name in NAMES:
        q = forecasts[name]
        check((q>=0).all() and np.allclose(q.sum(axis=1),1.,rtol=0,atol=1e-12),"probability mass")
        best = (q>=q.max(axis=1,keepdims=True)-1e-15).argmax(axis=1)
        loss = 1+(q*q).sum(axis=1)-2*q[np.arange(len(y)),y]
        rows.append(np.column_stack((best==y,loss)))
    return np.stack(rows,axis=1)


def score(rotations,panels,verify=None):
    outputs = {}
    for d,(donors,learned,_) in rotations.items():
        panel = panels[d]
        inputs = panel.inputs
        lookup = donors.read(inputs)
        for m in BUDGETS:
            for seed in SEEDS:
                forecast = learned[seed,m].issue(inputs,lookup)
                k = d,m,seed
                stamp = digest(forecast)
                if verify is None:
                    check(panel.paths is None,"visible evaluation labels before forecast")
                    outputs[k] = stamp
                else:
                    check(stamp==verify[k],"predictions changed after release")
                    outputs[k] = evaluate(forecast,panel.paths)
    return outputs


def paired(z):
    rng = np.random.default_rng(2412656)
    draws = rng.integers(0,len(z),(4000,len(z)))
    means = z[draws].mean(axis=1)
    return {k:[float(z[:,i].mean()),*np.quantile(means[:,i],[.025,.975]).tolist()]
            for i,k in enumerate(("hit","brier"))}


def summary(repeated,keys,mask,population,detail):
    if not mask.any():
        return dict(tasks=0,trials=0)
    # Average across deployment repetitions before any resampling.
    average = repeated.mean(axis=0)[mask]
    means = collapse(average.reshape(len(average),-1),keys[mask]).reshape(-1,len(NAMES),2)
    metrics = {}
    for j,name in enumerate(NAMES):
        h,b = means[:,j].mean(axis=0)
        row = dict(hit=float(h),brier=float(b))
        if population:
            row["population_hit"] = float(average[:,j,0].sum()/population)
        metrics[name] = row
    info = dict(tasks=len(means),trials=len(average),scores=metrics)
    if detail:
        pairs = (("unlabeled","equal"),("unlabeled","current"),("labeled","unlabeled"),
                 ("labeled","local"),("labeled","equal_labeled"))
        info["paired"] = {f"{a}_{b}":paired(means[:,NAMES.index(a)]-means[:,NAMES.index(b)])
                           for a,b in pairs}
    return info


def reports(scores,panels,rotations):
    flags = {}
    for d,(_,_,source) in rotations.items():
        x,y = source
        inputs = [item[-1] for item in panels[d].inputs]
        _,input_combo = novelty(x,inputs)
        _,output_combo = novelty(y,WORDS[panels[d].paths])
        flags[d] = dict(all=np.ones(len(inputs),dtype=bool),
                        input=input_combo,target=output_combo)
    results,frontier = {},{}
    for key in ("overall",*DOMAINS):
        used = DOMAINS if key=="overall" else (key,)
        identities = np.concatenate([panels[d].tasks for d in used])
        trials = sum(len(panels[d].roster) for d in used)
        conditions = {name:np.concatenate([flags[d][name] for d in used])
                      for name in ("all","input","target")}
        result = {}
        for m in BUDGETS:
            values = np.stack([np.concatenate([scores[d,m,k] for d in used]) for k in SEEDS])
            result[str(m)] = {g:summary(values,identities,mask,trials if g=="all" else None,
                                        m==8 and g=="all") for g,mask in conditions.items()}
        baseline = result["0"]["all"]["scores"]["current"]["brier"]
        def stable(policy):
            return next((m for m in BUDGETS[1:] if all(
                result[str(n)]["all"]["scores"][policy]["brier"]<baseline for n in BUDGETS if n>=m)),None)
        frontier[key] = {policy:stable(policy) for policy in ("unlabeled","labeled","local","fixed")}
        results[key] = result
    return results,frontier


def judge(report):
    def test(policy,alternative):
        values = {}
        for key in ("overall",*DOMAINS):
            table = report[key]["8"]["all"]["scores"]
            diff = {metric:table[policy][metric]-table[alternative][metric] for metric in ("hit","brier")}
            values[key] = diff["brier"]<=(-.001 if key=="overall" else .005) and diff["hit"]>=-.02
        return values
    return {name:{arm:test(name,arm) for arm in others} for name,others in (
                ("unlabeled",("current","equal")),("labeled",("local","unlabeled")))}


def run(repo):
    # Each domain runs once as a supplier for the other two tests.
    sources = {d:supplier(repo,d) for d in DOMAINS}
    rotations,control,rosters = {},{},{}
    for d in DOMAINS:
        partners = [k for k in DOMAINS if k!=d]
        source = [sources[name][0] for name in partners]
        donors = Donors.fit(source)
        roster,policies = prepare(repo,d,donors)
        x = [item[-1] for p in source for item in p.inputs]
        y = np.concatenate([WORDS[p.paths] for p in source])
        rotations[d] = donors,policies,(x,y)
        rosters[d] = roster
        control[d] = dict(donors=partners,charged=sum(sources[k][1]["bytes"] for k in partners),
                          weights=summarize_weights(policies))
    hidden = read(repo,"evaluation",False)[5]
    committed = score(rotations,{d:subset(hidden,[d]) for d in DOMAINS})
    released = read(repo,"evaluation",True)[5]
    check(hidden.ids==released.ids and hidden.inputs==released.inputs and
          not set(released.tasks)&set.union(*rosters.values()),"identity or forecast leakage")
    panels = {d:subset(released,[d]) for d in DOMAINS}
    scores = score(rotations,panels,committed)
    report,frontier = reports(scores,panels,rotations)
    tests = judge(report)
    return dict(wire={k:s[1] for k,s in sources.items()},control=control,
                repetitions=len(SEEDS),forecasts=len(committed),results=report,frontier=frontier,
                tests=tests,passed={k:all(all(v.values()) for v in tests[k].values()) for k in tests})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))
