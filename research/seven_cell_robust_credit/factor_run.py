"""Additional, descriptive arm comparisons on the complete, previously reported paired tape."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
import multiprocessing
import os
from pathlib import Path
import sys
from time import perf_counter_ns as clock,process_time_ns as cpu

from fresh_splice import HERE,WEIGHTS,S,COHORTS,LAWS,budget,encode,pin,setup,wire
from pairlog_run import proposal,put,protocol
from pairlog import BATCH
from scale_audit import check

N = 131072
ARM = ("Q46","B17","composed","joint","direct","adam","full","analytic")
EXTRA = {
    "joint":"73e26f82a2739699d8bd87c51cf694fe56d3e5c55ed19c606454c73cd7b916c1",
    "full":"34399e4fdb596bb4f3ef0893588e9d19e145ab3a8c8211df561b91b13cd62042",
    "adam":"58010714fd40da0b9d78a542a9889cac4ec3c31f95e4900262393cb433208690",
    "direct":"00706cd6043c6d7e9fe17fe376d57bd893bd1da06e8d95394e466005b7f8b220"
}
RECEIPT = "e7b78358ce8bf2c25ac61f77b6828c3ac55956100e8a8963cab5d288c0092bba"
CUTS = (0,1,3,5,10,20,51)
JOBS = 6


def manifest():
    return wire(dict(stage="candidates_frozen",selection_law="learned",
                     previous=RECEIPT,arm=ARM,pins={**EXTRA,**WEIGHTS},
                     comparison="descriptive_after_observation",n=N,
                     code=pin(Path(__file__).read_bytes()),batch=BATCH,
                     prior=pin(wire(protocol()))))


def fingerprint(models):
    return {arm:{k:pin(x.tobytes(order="C")) for k,x in obj.network.items()}
            for arm,obj in models.items()}


def boot(gen,archive,lib,independent,original,trial,paths,validate=False):
    global info,truth,folder,output,tape,handles,models,checkpoints,pre
    folder,output,handles = original,trial,[]
    check(len(paths)==len(EXTRA))
    check(pin((folder/"complete").read_bytes())==RECEIPT)
    rec = json.loads((folder/"complete").read_bytes())
    check(rec["prefixes"][-1]["pairs"]==N and (folder/"seal").read_bytes()==wire(protocol()))
    tape = (folder/"entropy").read_bytes()
    check(len(tape)==32*N and pin(tape)==rec["entropy"])
    info = setup(gen,archive,lib,handles)
    models = dict(info[2])
    checkpoints = dict(zip(EXTRA,paths,strict=True))
    for name,path in checkpoints.items():
        raw = path.read_bytes()
        check(pin(raw)==EXTRA[name])
        models[name] = type(models["E6"])(json.loads(gzip.decompress(raw)))
    pre = fingerprint(models)
    check(all(sum(x.size for x in obj.network.values())==4324 for obj in models.values()))
    if validate:
        return
    seal = manifest()
    check((output/"seal").read_bytes()==seal)
    truth = info[6](independent,seal)


def one(meta,world,arm,audit,cal):
    interface,flow,_,legal,argmax,gate,_,counts,_ = info
    source = "E6" if arm=="analytic" else arm
    actions = {}
    def play(tag,public,state,mask,key):
        check(tag=="candidate" and legal(public,state)==mask)
        pred = models[source].predict(public,state)
        a = argmax(pred,mask)
        b = a
        if arm in ("Q46","analytic") and a>=4:
            prob = pred["bank"][7]
            check(type(prob) is float and 0<=prob<=1)
            direct = 5 if prob>.5 else 4
            q = F(prob)*S
            side = gate(a,max(0,q//1-3),min(S,-(-q//1)+3))
            check(side in (4,5))
            audit[arm+"/hia_diagnostic"] += 1
            audit[arm+"/ties"] += int(prob==.5)
            audit[arm+"/side_diff"] += int(side!=direct)
            changed = direct if arm=="analytic" else side
            if arm=="analytic":
                b = direct
            level = next(n for n in CUTS if 100*abs(F(prob)-F(1,2))<=n)
            actions[key] = (a,changed,prob,level)
        audit[arm+"/full"] += 1
        check(type(b) is int and 0<=b<=5 and mask[b])
        return b
    env = flow.ReachableOriginalPolicy(world,interface,models["E6"],truth,play,counts,budget)
    values = {}
    for law in LAWS:
        values[law] = encode(env.evaluate(law,"candidate")["joint"])
    if arm in ("Q46","analytic"):
        for (law,key),p in env.posteriors.items():
            a,b,prob,level = actions[key]
            label = "/".join((meta["split"],law,arm,str(level)))
            v = cal.setdefault(label,Counter())
            v["submit"] += 1
            v["wrong"] += int(p!=F(1,2) and (p>F(1,2))!=(b==5))
            if a!=b:
                v["change"] += 1
                v["harm"] += int((b-a)*(p-F(1,2))<0)
            v["max_gap_ppm"] = max(v["max_gap_ppm"],-(-(abs(F(prob)-p)*10**6)//1))
    return values


def itempath(trial,i):
    return trial/f"factor{i:04d}.gz"


def blockfile(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def compute(i):
    start = cpu()
    old = info[7].copy()
    ref = gzip.decompress((folder/f"joint{i:04d}.gz").read_bytes())
    check(pin(ref)==blockfile(folder/f"subset{i:04d}.gz")["sha"])
    stored = json.loads(ref)
    check(len(stored)==BATCH)
    rows,cal,audit = [],{},Counter()
    for pos,pair in enumerate(stored):
        idx = i*BATCH+pos
        check(len(pair)==2)
        for j,row in enumerate(pair):
            meta,world = proposal(info[0],tape,j,idx)
            check(all(row[k]==v for k,v in meta.items()))
            offset = (2*idx+j)%len(ARM)
            out = {}
            for arm in ARM[offset:]+ARM[:offset]:
                out[arm] = one(meta,world,arm,audit,cal)
            rows.append(out)
    info[-1]()
    check(fingerprint(models)==pre and all(pin(p.read_bytes())==EXTRA[k] for k,p in checkpoints.items()))
    counts = info[7]-old
    check(counts["complete_conditional_PMFs"]==counts["conditional_PMF_attempts"]==BATCH*4*len(ARM))
    check(sum(audit[k+"/full"] for k in ARM)==counts["policy_callback_returns"])
    raw = wire(rows)
    stamp = dict(batch=i,calibration=cal,old=pin(ref),sha=pin(raw),counts=counts,audit=audit,
                 worker_cpu_ns=cpu()-start)
    put(itempath(output,i),gzip.compress(raw,compresslevel=2,mtime=0))
    put(output/f"done{i:04d}",wire(stamp))
    return i


def merge(folder,trial):
    summary = Counter()
    count = Counter()
    cal = {}
    pairs = []
    worker = 0
    for i in range(N//BATCH):
        ledger = json.loads((trial/f"done{i:04d}").read_bytes())
        check(i==ledger["batch"] and ledger["old"]==blockfile(folder/f"subset{i:04d}.gz")["sha"])
        check(ledger["sha"]==pin(gzip.decompress(itempath(trial,i).read_bytes())))
        pairs.append([i,ledger["old"],ledger["sha"]])
        summary.update(ledger["audit"])
        count.update(ledger["counts"])
        worker += ledger["worker_cpu_ns"]
        for name,group in ledger["calibration"].items():
            v = cal.setdefault(name,Counter())
            v["max_gap_ppm"] = max(v["max_gap_ppm"],group.pop("max_gap_ppm"))
            v.update(group)
    budget(count)
    previous = json.loads((folder/"complete").read_bytes())["prefixes"][-1]["counts"]
    check(previous["interval_full"]==summary["Q46/full"] and previous["E6_full"]==summary["analytic/full"])
    return dict(summary=summary,counts=count,calibration=cal,worker_cpu_ns=worker,
                old=RECEIPT,fingerprint=pin(wire(pairs)),seal=pin(manifest()),workers=JOBS)


def run(mode,gen,archive,lib,independent,original,trial,*files):
    start = clock()
    params = (gen,archive,lib,independent,original,trial,files)
    check(mode in ("check","run","resume"))
    boot(*params,validate=True)
    if mode=="check":
        print("validated",pin(manifest()))
        return
    if mode=="run":
        trial.mkdir(mode=0o700)
        put(trial/"seal",manifest())
    check((trial/"seal").read_bytes()==manifest() and not (trial/"complete").exists())
    tasks = [i for i in range(N//BATCH) if not (trial/f"done{i:04d}").exists()]
    with ProcessPoolExecutor(max_workers=JOBS,mp_context=multiprocessing.get_context("spawn"),
                             initializer=boot,initargs=params) as ex:
        for i in ex.map(compute,tasks):
            if i%16==15 or i==0:
                print("paired",BATCH*(i+1),flush=True)
    report = merge(original,trial)
    report.update(wall_ns=clock()-start,mode=mode)
    put(trial/"complete",wire(report))
    print("finished",pin(wire(report)),report["counts"]["complete_conditional_PMFs"])


if __name__=="__main__":
    os.umask(0o077)
    run(sys.argv[1],*map(Path,sys.argv[2:]))
