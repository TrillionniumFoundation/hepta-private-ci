"""Disjoint official-test replication with paired, scenario-stratified resampling."""
from pathlib import Path
import json
import sys
import numpy as np

from suffix_inputs import LANG, HELD, read, split, body, check, sha
from suffix_evaluate import dataset, qualify, measure, summarize
from suffix_merge import arrivals_from, collect
from suffix_route import Circuit


def remainder(archive,folder):
    plan,lang,scenarios,labels = dataset(folder)
    raw = read(archive)
    training,first,counts = split(raw)
    check(sha(body(first))==plan["test_sha256"] and sha(body(training))==plan["train_ids"],
          "first panel identity")
    disallowed = {i for i,s,z in first}
    seen = {x for i in training for x in raw[i][2]}
    seen.update(bytes.fromhex(x) for i,s,z in first for x in z)
    extra = []
    for i in sorted(raw,key=lambda t:(sha(("eval-v1/"+str(t)).encode()),t)):
        part,s,z = raw[i]
        if part!="test" or i in disallowed or min(map(len,z))<16 or seen.intersection(z):
            continue
        extra.append([i,s,[x.hex() for x in z]])
        seen.update(z)
    check(not disallowed.intersection(i for i,s,z in extra),"separation")
    check(len(extra)>0 and {s in HELD for i,s,z in extra}=={True,False},"missing group")
    rows = [bytes.fromhex(x) for i,s,z in extra for x in z]
    x = np.full((len(rows),max(map(len,rows))+1),-1,dtype=np.int64)
    for i,line in enumerate(rows):
        x[i,:len(line)] = list(line)
        x[i,len(line)] = 29
    names = np.repeat([s for i,s,z in extra],len(LANG))
    locales = np.tile(np.arange(len(LANG)),len(extra))
    by = {s:int((names==s).sum()//len(LANG)) for s in sorted(counts)}
    meta = dict(extra_rows=len(extra),by=by,extra_sha256=sha(body(extra)),
                first_sha256=plan["test_sha256"],train_ids=plan["train_ids"])
    return plan,meta,(lang,scenarios,labels),(locales,names,x)


def paired(metrics,lang,scenarios,seed):
    hit,loss,right,total,chosen,debug = metrics
    check(np.array_equal(lang.reshape(-1,3),np.tile(np.arange(3),(len(lang)//3,1))),"ID layout")
    check(np.array_equal(scenarios,np.repeat(scenarios[::3],3)),"ID strata")
    ids = scenarios[::3]
    features = np.column_stack([loss[1]-loss[4],total,hit[4].sum(axis=1)-hit[1].sum(axis=1),
                                hit[4].all(axis=1).astype(int)-hit[1].all(axis=1).astype(int),
                                np.ones(len(lang))]).reshape(-1,3,5)
    rng = np.random.Generator(np.random.PCG64(seed))
    strata = [(int(s in HELD),features[ids==s]) for s in sorted(set(ids))]
    names = [l+"-"+group for l in LANG for group in ("seen","held")]+["all"]
    def stats(s):
        t = np.concatenate((s.reshape(len(s),6,5),s.sum(axis=(1,2))[:,None,:]),axis=1)
        return np.stack([t[:,:,0]/t[:,:,1],t[:,:,2]/(8*t[:,:,4]),t[:,:,3]/t[:,:,4]],axis=2)
    original = np.zeros((1,3,2,5))
    for j,rows in strata:
        original[0,:,j,:] += rows.sum(axis=0)
    batches = []
    for _ in range(100):
        draws = np.zeros((100,3,2,5))
        for j,rows in strata:
            index = rng.integers(0,len(rows),size=(100,len(rows)))
            draws[:,:,j,:] += rows[index].sum(axis=1)
        batches.append(stats(draws))
    samples = np.concatenate(batches)
    interval = np.quantile(samples,[.025,.975],axis=0)
    point = stats(original)[0]
    return {name:dict(point=point[i].tolist(),lo=interval[0,i].tolist(),
                      hi=interval[1,i].tolist()) for i,name in enumerate(names)}


def main(archive,folder,*paths):
    plan,meta,first,other = remainder(archive,folder)
    print(meta,flush=True)
    levels,details = [],{}
    for n,sources in collect(plan,arrivals_from(paths)):
        net = Circuit(sources)
        lang,scenarios,x = other
        metrics = measure(net,x,lang)
        summary,details[n] = summarize(metrics,lang,scenarios)
        summary["size"] = n
        levels.append(summary)
        print(n,summary["all"],flush=True)
    ci2 = paired(metrics,lang,scenarios,528002)
    lang,scenarios,x = first
    original = measure(net,x,lang)
    ci1 = paired(original,lang,scenarios,528001)
    saved = json.loads(Path("suffix_scores.json").read_bytes())["levels"][-1]
    z,_ = summarize(original,lang,scenarios)
    check(all(z[k]==saved[k] for k in ("all","groups")) and
          z["debug"]["completion"]==saved["debug"]["completion"],"first replication")
    result = dict(meta=meta,qualification=qualify(levels),levels=levels,
                  paired=dict(first=ci1,other=ci2),numpy=np.__version__)
    print(result["qualification"],flush=True)
    print("other",ci2["all"],flush=True)
    Path("suffix_repeat.json").write_bytes(body(result))
    Path("suffix_repeat_scenarios.json").write_bytes(body(details))


if __name__=="__main__":
    main(*sys.argv[1:])
