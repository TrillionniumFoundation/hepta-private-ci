"""Freeze every terminal decision without parsing the outcome column."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from cross import BASES, HERE, Kernel, Q, isotonic, local_fit, predict
from fashion import save
from writers import ensure, identity

DATA = dict(train="8d6ec72ddf9750680f3ac72418ba2aca004eb715a9e79e03a1724117bfcb529b",
            test="49209d5a0aa032afe4735f6d00251a644dbb91f718c8fba69adae52523bebe22")
PIN = "542661e38e93a06770827a7762da22dc0b90b4d193f1d0ca728b4077cc3f122c"
SIZE = 20*512


def path(data,split):
    f = data/f"kmnist_{split}.csv"
    ensure(sha256(f.read_bytes()).hexdigest()==DATA[split],"corpus identity")
    with f.open("rb") as src:
        h = src.readline().strip().split(b",")
        ensure(h[0]==b"label" and len(h)==785,"CSV layout")
    return f


def transfer(libs,data,root):
    raw = gzip.decompress((HERE/"cross_programs.json.gz").read_bytes())
    ensure(sha256(raw).hexdigest()==PIN,"published development output")
    rules = {k:tuple(v[:2]) for k,v in json.loads(raw)["programs"].items()}
    rules.update(global_emp=(0,0),local_emp=(1,0))
    kernel = Kernel(libs)
    train = np.loadtxt(path(data,"train"),delimiter=",",skiprows=1,max_rows=800+SIZE,dtype=np.int32)
    y,x = train[:,0],train[:,1:]
    q = np.loadtxt(path(data,"test"),delimiter=",",skiprows=1,usecols=range(1,785),dtype=np.int32)
    ensure(x.shape==(11040,784) and q.shape==(10000,784) and y.min()>=0 and y.max()<10,"shapes")
    ensure(all(z.min()>=0 and z.max()<=255 for z in (x,q)),"pixels")
    store,records = {},{}
    for base in BASES:
        start = kernel.calls
        words,checks = predict(base,x[:800],y[:800],np.concatenate((x[800:],q)))
        satisfied = words[:SIZE,2]==y[800:]
        # The remaining 10,000 rows have no outcome available to this routine.
        parts = {k:[] for k in [*rules,"raw","isotonic","predicted_class"]}
        billing = dict.fromkeys(rules,0)
        for b in range(20):
            cal = slice(b*512,b*512+512)
            obs,correct = words[cal],satisfied[cal]
            query = words[SIZE+500*b:SIZE+500*(b+1)]
            ensure(query[0,0]==obs[0,0]==0 and len(query)==500,"partition")
            cache = {}
            for name,rule in rules.items():
                if rule not in cache:
                    old = kernel.calls
                    fitted = local_fit(obs,correct,*rule,query,kernel)
                    cache[rule] = (fitted,kernel.calls-old)
                values,cost = cache[rule]
                parts[name].append(values)
                billing[name] += cost
            parts["raw"].append((query[:,1]*Q+3)//7)
            parts["isotonic"].append(isotonic(obs,correct,query))
            parts["predicted_class"].append(query[:,2])
        ids = {}
        for k,a in parts.items():
            m = np.stack(a).astype("<i8")
            ensure(m.shape==(20,500) and m.min()>=0 and m.max()<=(9 if k=="predicted_class" else Q),
                   "prediction range")
            ids[k] = identity(m)
            store[f"{base}_{k}"] = m
        records[base] = dict(all_features=identity(words),digests=ids,integer_checks=checks,
                             calibration_correct=int(satisfied.sum()),hia=kernel.calls-start,
                             logical_hia=billing,logical_fits={k:20 for k in [*rules,"isotonic"]},
                             physical_hia_fits=20*len(set(rules.values())),isotonic_fits=20)
    with (root/"frozen.npz").open("xb") as h:
        np.savez(h,**store)
    return dict(inputs=DATA,selection=PIN,predictions=records,shape=[20,500],q=Q,
                trials_per_base=10000,physical_hia=kernel.calls,rule_ids=rules)


if __name__=="__main__":
    lib,source,target = map(Path,sys.argv[1:])
    record = transfer(lib,source,target)
    out = target/"cross_freeze.json"
    save(out,record)
    print(sha256(out.read_bytes()).hexdigest(),record["physical_hia"])
