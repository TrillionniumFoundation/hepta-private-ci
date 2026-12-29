"""Paired, validated replay on complete observations. The models stay outside."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from chapter_replication import save,SEEDS
from chapter_score import vector_id
from prefix_kernel import online,starts
from prefix_evaluate import KEYS,ALL
from prefix_experiment import PLAN as PREFIX
from prefix_machine import (prepare,check_batch,check,digest,Packet,pure,CAP,HEAD,PLAN)


def packets(p,lens):
    s = starts(lens)
    check(int(max(lens))<=CAP and len(p)==int(sum(lens)),"whole messages")
    data = np.zeros((len(p),8),dtype="<u8")
    data[s,0] = 1
    data.view("<f8")[:,1:] = p
    n = 0
    at = 0
    for m in lens:
        if n+int(m)>CAP:
            yield HEAD.pack(n)+data[at:at+n].tobytes(),n
            at += n
            n = 0
        n += int(m)
    if n:
        yield HEAD.pack(n)+data[at:at+n].tobytes(),n


ORDER = "HCCHCHHC"


def replay(funcs,group):
    batches = []
    expected = []
    for blob,n in group:
        target = pure(blob)
        check(len(target)==8*n,"output")
        for f in funcs.values():
            b = Packet(blob,len(target))
            check(f(*b.args)==0 and b.read(len(target))==target,"preheat")
        batches.append((Packet(blob,len(target)),target))
        expected.append(target)
    trials = []
    for tag in ORDER:
        f = funcs[tag]
        ns = 0
        for b,target in batches:
            # Clear outside the measured interval for both implementations.
            b.dst.raw = b.fill
            t = perf_counter_ns()
            rc = f(*b.args)
            ns += perf_counter_ns()-t
            check(rc==0 and b.read(len(target))==target,"strict")
        trials.append(ns)
    return np.frombuffer(b"".join(expected),dtype="<f8"),trials,len(batches)


def run(build,data,results,out):
    funcs,proof = prepare(build)
    checks = check_batch(funcs)
    src = data/"streams.json"
    prev = results/"prefix_results.json"
    conf,score = [json.loads(f.read_bytes()) for f in (src,prev)]
    check(conf["plan"]==score["plan"]==PREFIX and
          score["streams"]==digest(src) and score["names"]==list(ALL),"run")
    check([(x["seed"],x["key"]) for x in conf["rows"]]==
          [(s,k) for s in SEEDS for k in KEYS],"coverage")
    index = ALL.index("full_share")
    records = []
    for r,u in zip(conf["rows"],score["rows"],strict=True):
        name = str(r["seed"])+"_"+r["key"]
        a = data/(name+".npz")
        check(r["file"]==a.name and digest(a)==r["sha"] and
              (r["seed"],r["key"])==(u["seed"],u["key"]),"batch")
        with np.load(a,allow_pickle=False) as f:
            p,lens = f["p"],f["lens"]
        lens = lens.astype(np.int64)
        check(vector_id(p)==r["values"] and p.shape==(r["targets"],7),"probabilities")
        ref = np.load(results/(name+".npy"),allow_pickle=False)
        check(vector_id(ref)==u["per_sequence"],"expected")
        actual,ns,batches = replay(funcs,packets(p,lens))
        y,_ = online(p,lens)
        pred = y[:,2]
        error = np.abs(np.add.reduceat(-np.log(actual),starts(lens))-ref[:,index])
        check(np.array_equal(np.add.reduceat(-np.log(pred),starts(lens)),ref[:,index]),
              "same sequence reference")
        check(np.allclose(actual,pred,rtol=1.e-12,atol=0) and error.max()<1.e-8,"reference")
        records.append(dict(seed=r["seed"],panel=r["key"],sequences=len(lens),
                     targets=len(actual),batches=batches,ns=ns,
                     exact=int((actual==pred).sum()),input=r["values"],output=vector_id(actual),
                     max_abs=np.abs(actual-pred).max(),max_sequence_error=error.max(),
                     max_relative=np.abs(actual/pred-1.).max(),nll=-np.log(actual).mean()))
        print(name,batches,len(actual),round(sum(ns)/1.e6,2),int((actual!=pred).sum()),flush=True)
    # Also isolate the call cost of tiny packets without changing observation order.
    tiny = []
    for n in (1,8,64,512,4096,16384):
        sub = p[:n]
        y,times,batches = replay(funcs,packets(sub,np.array([n],dtype=int)))
        check(len(y)==n and batches==1,"length")
        tiny.append(dict(n=n,ns=times,output=vector_id(y)))
    save(out,dict(plan=PLAN,images=proof,probes=checks,order=ORDER,scores=digest(prev),
         source=digest(Path(__file__)),streams=digest(src),timing_probes=tiny,rows=records,
         online_training_speedup=False,production=False,settlement=False))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
