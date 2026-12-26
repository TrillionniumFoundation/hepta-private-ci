"""Offline local edits, with frozen shared predictions and separate leave-owner-out controls."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from ..direct_shards.fit import solve_model,stats
from ..direct_shards.scoring import metrics
from ..direct_shards.wire import N
from ..direct_stream.protocol import start
from ..direct_stream.reference import panels,predict,replay,solve
from ..model import check
from .edit import compare,permutations,replicate
from .lock import HERE,bind


EDIT = ("personal","local_zero","local_half","all_edit","other_edit","shuffled_edit")
CONTROLS = ("distributed","flat","rate","central")
EXTRA = ("other","shuffled")
VARIANTS = EDIT+EXTRA+CONTROLS


def scores(outputs):
    ids = np.concatenate([s[0] for s in outputs])
    y = np.concatenate([s[1] for s in outputs])
    pred = {name:np.concatenate([s[2][name] for s in outputs]) for name in VARIANTS}
    scored = {k:metrics(v,y,ids) for k,v in pred.items()}
    return dict(rows=len(ids),tasks=len(np.unique(ids)),scores=scored)


def check_control(record,ref):
    check((record["rows"],record["tasks"])==(ref["rows"],ref["tasks"]),"counts")
    for name in CONTROLS:
        check(record["scores"][name]==ref["scores"][name],"known policy")


def new_predictions(blocks,models,shared,shadows,pooled,rate):
    xx,yy,ids = (np.concatenate(v) for v in zip(*blocks,strict=True))
    out = dict(flat=np.full(len(xx),.5),rate=np.full(len(xx),rate),
               central=np.clip(xx.astype(float)@pooled[1:]+pooled[0],0.,1.))
    for name in ("distributed","shuffled"):
        centers = [shared]*8 if name=="distributed" else shadows
        out[name] = np.concatenate([predict(x,centers[i]) for i,(x,_,_) in enumerate(blocks)])
    for name in EDIT+("other",):
        values = []
        for i,(x,_,_) in enumerate(blocks):
            value = models[name][i]
            values.append(np.clip(x.astype(float)@value[1:]+value[0],0.,1.))
        out[name] = np.concatenate(values)
    check(all(np.isfinite(value).all() for value in out.values()),"predictions")
    return ids,yy,out


def merged(groups):
    return tuple(np.concatenate(v) for v in zip(*groups,strict=True))


def evaluate(key,waves,frozen,reference):
    outputs,records,timing = [],[],[]
    models = {name:[start().astype(float) for _ in range(8)] for name in EDIT+("other",)}
    shadows = [start() for _ in range(8)]
    history = [[] for _ in range(8)]
    rate,pooled,shared = .5,start(),start()
    trained = False
    for phase,(blocks,oracle) in enumerate(zip(waves,reference,strict=True)):
        tick = perf_counter_ns()
        outputs.append(new_predictions(blocks,models,shared,shadows,pooled,rate))
        current = scores(outputs[-1:])
        old = frozen["waves"][phase]
        check_control(current,old)
        raw = outputs[-1][-1]["distributed"].astype("<f8").tobytes()
        check(sha256(raw).hexdigest()==old["predictions"],"pre-update model")
        if phase and not trained:
            check(np.array_equal(outputs[-1][-1]["personal"],outputs[-1][-1]["local_half"]),
                  "unchanged prior")
        predicted = perf_counter_ns()
        shared = np.frombuffer(oracle.training.state[-4*N:],"<f4").copy()
        budget = oracle.bill
        schedule = dict(original=budget["spent"],shadows=8*budget["spent"],
                        rows=budget["credit"],local=0)
        no_update = not trained
        trained |= bool(old["accepted"])
        permuted = permutations(blocks,key)
        changed = sum(int(np.sum(y!=p)) for (_,y,_),p in zip(blocks,permuted,strict=True))
        for i,((x,y,_),p) in enumerate(zip(blocks,permuted,strict=True)):
            history[i].append((np.c_[np.ones(len(y)),x],y.astype(float),p.astype(float)))
        prefix = [merged(v) for v in history]
        merged_at = perf_counter_ns()
        rows = [(a,y) for a,y,_ in prefix]
        full,labels = merged(rows)
        rate = float(labels.mean())
        pooled,_ = solve_model(stats(full[:,1:],labels))
        all_centers,schedule["all_upload"] = replicate([pooled]*8)
        all_at = perf_counter_ns()
        leave = []
        for i in range(8):
            xa,ya = merged(rows[:i]+rows[i+1:])
            leave.append(solve_model(stats(xa[:,1:],ya))[0])
        others,schedule["other_upload"] = replicate(leave)
        models["other"] = others
        other_at = perf_counter_ns()
        shadow_accept,shadow_cost = 0,0
        for i in range(8):
            data = [(a,y if j==i else z) for j,(a,y,z) in enumerate(prefix)]
            shadows[i],proof,_ = solve(data,shadows[i],budget)
            shadow_accept += sum(proof.state[:proof.count])
            shadow_cost += sum(proof.paid.values())+8
        check(shadow_cost==schedule["shadows"],"counterfactual bytes")
        shuffled_at = perf_counter_ns()
        # Fit each control separately, even when local data and matrices coincide.
        centers = dict(personal=[shared]*8,local_zero=[np.zeros(N)]*8,local_half=[start()]*8,
                       all_edit=all_centers,other_edit=others,shuffled_edit=shadows)
        clocks = {k:Counter() for k in EDIT}
        maximum = dict(difference=0.,gradient=0.,change=-float("inf"),contraction=-float("inf"))
        for i,(a,y) in enumerate(rows):
            for offset in range(len(EDIT)):
                arm = EDIT[(offset+i+phase)%len(EDIT)]
                center = centers[arm][i].astype(float)
                models[arm][i],audit,run = compare(a,y,center,(phase+i)%2)
                clocks[arm].update(run)
                for metric,value in audit.items():
                    maximum[metric] = max(value,maximum[metric])
            for arm in ("local_half","all_edit","other_edit","shuffled_edit"):
                change = np.linalg.norm(models["personal"][i]-models[arm][i])
                distance = np.linalg.norm(shared.astype(float)-centers[arm][i].astype(float))
                maximum["contraction"] = max(maximum["contraction"],float(change-distance))
        check(maximum["contraction"]<=1e-9,"nonexpansive")
        done = perf_counter_ns()
        records.append(dict(**current,traffic=schedule,changed=changed,no_prior_step=no_update,
                            shadow_accept=shadow_accept,audit=maximum,
                            largest_local_prefix=max(len(y) for _,y in rows)))
        timing.append(dict(predict_audit=predicted-tick,append=merged_at-predicted,
                           pooled=all_at-merged_at,others=other_at-all_at,
                           shadows=shuffled_at-other_at,edits_audit=done-shuffled_at,
                           edit_clocks=clocks,total=done-tick))
    record = dict(waves=records,all=scores(outputs),later=scores(outputs[1:]))
    for subset in ("all","later"):
        check_control(record[subset],frozen[subset])
    return record,timing


def run(archive,*args):
    begin = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,frozen = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        data = dict(panels(archive,prior))
        projected = perf_counter_ns()
        check(data.keys()==frozen["panels"].keys() and len(data)==12,"panels")
        results,clock = {},{}
        for key,waves in data.items():
            tick = perf_counter_ns()
            comparison,reference = replay(waves)
            check(comparison==frozen["panels"][key],"integer baseline")
            ref_time = perf_counter_ns()-tick
            results[key],measure = evaluate(key,waves,comparison,reference)
            clock[key] = dict(reference=ref_time,waves=measure)
    timing = dict(total=perf_counter_ns()-begin,binding=bound-begin,projection=projected-bound,
                  panels=clock)
    (folder/"timing.json").write_text(json.dumps(timing,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=results)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
