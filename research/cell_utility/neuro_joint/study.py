"""Only a numerical transfer ablation. No worker obtains production authorization."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing
import os
from pathlib import Path
import sys
import time

import numpy as np

from hia_online.check import require
from hia_online.joint import native_joint,pack
from hia_online.study_joint import moments,reference
from hia_online.study_pair import score
from prefix import DOMAINS,read,root,split,task_root
from temporal import features
from transfer_domain.freeze import TEACHERS,empty_audit,project
from transfer_domain.score import read_target
from transfer_domain.visibility import agent_view

HERE = Path(__file__).parent
NAMES = ("raw","memoryless","trace","lag","ema")


def simple(packet):
    # Independent filter with float64 values and explicit rounding to even in tick units.
    index = []
    for record in packet["episodes"]:
        old = np.zeros(64)
        for x in record["features"]:
            old = np.rint(old*.5)+np.asarray(x)*(1<<23)
            rank = sorted(range(64),key=lambda j:(-old[j],j))[:12]
            row = np.zeros(64,dtype=np.int64)
            row[rank] = old[rank]>0
            index.append(row)
    return np.asarray(index)


def representation(binary,episodes,domain,teacher):
    samples,y,keys = [],[],[]
    for ep in agent_view(episodes):
        rows = list(project(ep,empty_audit()))
        if not rows:
            continue
        k = task_root(domain,ep["task_id"])
        scope = root(["neuro-joint-v1",k,teacher,ep["trial"]])
        samples.append(dict(scope=scope,features=[b for b,_ in rows]))
        y.extend(label for _,label in rows)
        keys.extend([k]*len(rows))
    packet = dict(encoder=root("visible-64-v1"),episodes=samples)
    tick = time.perf_counter_ns()
    mapped,audit = features(binary,packet)
    duration = time.perf_counter_ns()-tick
    # Causal canary. Cut each sequence in half without changing any scope or preceding row.
    shortened,keep,offset = [],[],0
    for seq in samples:
        n = len(seq["features"])
        split_at = (n+1)//2
        shortened.append(dict(seq,features=seq["features"][:split_at]))
        keep.extend(range(offset,offset+split_at))
        offset += n
    cut,_ = features(binary,dict(packet,episodes=shortened))
    for name,v in mapped.items():
        require(np.array_equal(v[keep],cut[name]),"future dependence "+name)
    signals = dict(raw=np.asarray([f for s in samples for f in s["features"]]),
                   memoryless=mapped["memoryless"]>0,trace=mapped["trace"]>0,
                   lag=mapped["previous"]>0,ema=simple(packet))
    audit.update(shortened=len(keep),episodes=len(samples),n=len(y),tasks=len(set(keys)),
                 changed_from_ema=int(np.any(signals["trace"]!=signals["ema"],axis=1).sum()),
                 nonzero={k:int(v.sum()) for k,v in signals.items()})
    return {k:np.c_[v,np.ones(len(y),dtype=int)].astype(np.int64) for k,v in signals.items()},\
        np.asarray(y),np.asarray(keys),audit,duration


def local(job):
    archive,binary,domain,teacher = job
    tasks,eps = read(archive,domain,teacher)
    keep = set(split(tasks)[0])
    train = [e for e in eps if e["reward_info"]["reward"]==1 and
             task_root(domain,e["task_id"]) in keep]
    maps,y,_,audit,duration = representation(binary,train,domain,teacher)
    target = np.eye(2,dtype=np.int64)[y]
    tables = {k:moments(v,target) for k,v in maps.items()}
    for t in tables.values():
        pack(t,len(y))
    return domain+"_"+teacher,tables,audit,duration,os.getpid()


def key_for(name,drop):
    return "pooled" if (name,drop)==("raw","none") else name+"-"+drop


def merge(shards):
    info,summary = {},{}
    for name in NAMES:
        tables = {k:v[name] for k,v in shards.items()}
        require(all(t.shape==(65,67) and t.dtype==np.int64 and t.min()>=0 and t.max()<=8000
                    for t in tables.values()),"unexpected table")
        total = sum(tables.values())
        require(np.array_equal(total,sum(reversed(tables.values()))),"order")
        for drop in ["none",*shards]:
            table = total if drop=="none" else total-tables[drop]
            fresh = sum(v for k,v in tables.items() if k!=drop)
            require(np.array_equal(table,fresh),"withdrawal")
            key = key_for(name,drop)
            n = int(table[64,64])
            info[key] = table
            summary[key] = dict(rows=n,wire_bytes=len(pack(table,n)))
    return info,summary


def outcome(x,y,w):
    a = x@w
    return a[np.arange(len(y)),y]>a[np.arange(len(y)),1-y]


def paired(keys,y,correct):
    # Resample entire task identities, preserving trials and overlapping method comparisons.
    unique,ids = np.unique(keys,return_inverse=True)
    rng = np.random.default_rng(24122612)
    draw = rng.integers(0,len(unique),size=(4000,len(unique)))
    def aggregate(vals):
        return np.bincount(ids,weights=vals,minlength=len(unique))
    def metric(v):
        n = aggregate(np.ones(len(y)))
        cnt = [aggregate(y==a) for a in (0,1)]
        good = [aggregate(v*(y==a)) for a in (0,1)]
        def total(x):
            return x[draw].sum(axis=1)
        resampled = [total(aggregate(v))/total(n),sum(total(u)/total(t) for u,t in zip(good,cnt))/2]
        return [float(v.mean()),float(sum(u.sum()/t.sum() for u,t in zip(good,cnt))/2)],resampled
    (values,samples) = metric(correct["trace"])
    results = {}
    for k,v in correct.items():
        point,boot = metric(v)
        results[k] = {m:dict(rate=point[i],trace_minus=values[i]-point[i],
                              interval=np.quantile(samples[i]-boot[i],[.025,.975]).tolist())
                      for i,m in enumerate(["hit","balanced"])}
    passed = all(item["hit"]["trace_minus"]>=0 and item["balanced"]["trace_minus"]>0
                 for k,item in results.items() if k not in ("trace","lag"))
    return dict(tasks=len(unique),pass_pooled=passed,variants=results)


def run(chain,toolchain,compiler,archive,folder,bin_dir):
    binary = bin_dir/"temporal"
    jobs = [(archive,binary,d,t) for d in DOMAINS for t in TEACHERS]
    start = time.perf_counter_ns()
    with ProcessPoolExecutor(max_workers=4,mp_context=multiprocessing.get_context("spawn")) as pool:
        rows = list(pool.map(local,jobs))
    times = dict(workers_ns=time.perf_counter_ns()-start,projection_ns={k:t for k,_,_,t,_ in rows})
    shards = {k:v for k,v,_,_,_ in rows}
    require(len(shards)==4,"partitions")
    groups,summary = merge(shards)
    heads,info = native_joint(chain,toolchain,compiler,groups)
    times.update(info.pop("measurement"))
    for key,t in groups.items():
        summary[key].update(gap_q24=int(np.abs(heads[key]-reference(t)).max()))
    require(summary["pooled"]["rows"]==7725,"population")
    panels = {}
    lock = json.loads((HERE.parent/"hia_online/joint_results.json").read_bytes())
    for teacher in ("o4","gpt"):
        eps,_ = read_target(folder,teacher)
        maps,y,keys,audit,elapsed = representation(binary,eps,"telecom",teacher)
        times["projection_ns"][teacher] = elapsed
        require(len(y)==lock["panels"][teacher]["pooled"]["n"],"target population")
        detail,correct = {},{}
        for name,x in maps.items():
            detail[name] = {}
            for drop in ("none",*shards):
                key = key_for(name,drop)
                w = heads[key]
                stats = score(bin_dir/"replay",x,y,w.T)
                if name=="raw":
                    fkey = "pooled" if drop=="none" else "no_"+drop
                    expected = lock["panels"][teacher][fkey]
                    require(all(expected[k]==v for k,v in stats.items()),"unmatched original head")
                detail[name][drop] = stats
                if drop=="none":
                    correct[name] = outcome(x,y,w)
        panels[teacher] = dict(audit=audit,score=detail,comparison=paired(keys,y,correct))
    return dict(workers=len({pid for *_,pid in rows}),shards={k:a for k,_,a,_,_ in rows},
                panels=panels,train=summary,solver=info,measurement=times,
                passes=all(v["comparison"]["pass_pooled"] for v in panels.values()))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
