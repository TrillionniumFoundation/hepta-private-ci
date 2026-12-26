"""Verify four hosts' selection sums against independent dense arithmetic, then score locked masks."""
from base64 import b64decode
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
from struct import unpack_from
import sys

import numpy as np

from dialogue_data import make,fingerprint,record
from dialogue_eval import rates,trials
from dialogue_model import select
from host_control import stats,assemble,verify_stats,solve,collect
from host_pack import get,bytes_for
from host_peer import unwrap,SCALE,valid
from prefix import HERE

LOCK = ("HOSTS_PLAN.md","host_peer.py","host_pack.py","host_control.py","host_eval.py",
        "dialogue_data.py","dialogue_eval.py","dialogue_model.py","dialogue_inputs.json",
        "dialogue_results.json")


def read_loss(msg,i,key):
    payload = unwrap(msg,2,i,key)
    sizes = list(unpack_from("<4I",payload))
    flat = [int.from_bytes(payload[j:j+16],"little") for j in range(16,len(payload),16)]
    return sizes,[flat[j*15:j*15+15] for j in range(4)]


def predict(x,weights):
    scores = x.astype(np.int64)@weights.T.astype(np.int64)
    return np.argmax(scores[:,:4],axis=1),scores[:,4:]


def independent(tr,i,weights):
    take = (tr.held==1)&(tr.source%4==i)
    bucket,scores = predict(tr.x[take],weights)
    diff = scores-tr.y[take].astype(np.int64)[:,None]*SCALE
    loss,sizes = [],[]
    for k in range(4):
        a = diff[bucket==k].astype(object)
        sizes.append(len(a))
        loss.append((a*a).sum(axis=0).tolist())
    return sizes,loss


def links(loss,cap):
    valid(0<=cap<=3 and len(loss)==4 and all(len(row)==15 for row in loss))
    return [min((m for m in range(1,16) if m&(1<<i) and m.bit_count()<=cap+1),
                key=lambda m:(row[m-1],m.bit_count(),m)) for i,row in enumerate(loss)]


def selection(tr,folder,index):
    messages,g,b = stats(tr,folder/("fourstats"+index))
    verify_stats(tr,g,b)
    weights,broadcast = assemble(messages,g,b)
    valid(b64decode((folder/("candidates"+index+".b64")).read_bytes(),validate=True)==broadcast)
    keys = [sha256(sha256(bytes_for(tr,i)).digest()+broadcast).digest() for i in range(4)]
    validation = collect(folder/("fourval"+index),2,keys)
    totals = np.zeros((4,15),dtype=object)
    total_sizes = np.zeros(4,dtype=np.int64)
    for i,msg in enumerate(validation):
        sizes,loss = read_loss(msg,i,keys[i])
        valid((sizes,loss)==independent(tr,i,weights))
        totals += np.asarray(loss,dtype=object)
        total_sizes += sizes
    valid(total_sizes.sum()==33864)
    total_loss = totals.tolist()
    masks = {key:links(total_loss,cap) for cap,key in enumerate(["self","one","two"])}
    masks["pooled"] = [15]*4
    masks["all_train"] = [16]*4
    all_train = solve(g.sum(axis=(0,1)),b.sum(axis=(0,1)))
    params = np.vstack((weights,all_train))
    digests = lambda v: [sha256(entry).hexdigest() for entry in v]
    info = dict(stats=digests(messages),candidates=sha256(broadcast).hexdigest(),
                feedback=digests(validation),held=total_sizes.tolist(),masks=masks,
                aggregate_loss=[[str(v) for v in row] for row in total_loss],
                bytes=dict(stats=sum(map(len,messages)),fanout=len(broadcast)*4,
                           feedback=sum(map(len,validation))),
                diagnostics={})
    for key,ms in masks.items():
        if key!="all_train":
            se = sum(row[m-1] for m,row in zip(ms,total_loss,strict=True))
            edges = [[i,j] for i,m in enumerate(ms) for j in range(4) if i!=j and m&(1<<j)]
            info["diagnostics"][key] = dict(edges=edges,mse=se/SCALE**2/int(total_sizes.sum()))
    return params,info


def gather(tr,folder):
    w,a = selection(tr,folder,"1")
    v,b = selection(tr,folder,"2")
    valid(np.array_equal(w,v) and a==b)
    return w,a


def compare(y,group,main,baseline,seed=52826):
    n = int(group.max())+1
    d = main.astype(int)-baseline.astype(int)
    t = np.stack([np.bincount(group,weights=w) for w in (y,1-y,d*y,-d*(1-y))],axis=1)
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(20):
        indices = rng.integers(n,size=(100,n))
        total = np.stack([np.bincount(j,minlength=n) for j in indices])@t
        valid((total[:,:2]>0).all())
        draws.extend(.5*(total[:,2]/total[:,0]+total[:,3]/total[:,1]))
    lo,hi = np.quantile(draws,[.025,.975])
    return dict(delta=rates(y,main)["balanced"]-rates(y,baseline)["balanced"],
                lower=float(lo),upper=float(hi),draws=len(draws),seed=seed)


def values(bucket,scores,masks):
    return scores[np.arange(len(bucket)),np.take(masks,bucket)-1]/SCALE


def evaluation(weights,info,dev,root):
    policies = info["masks"].copy()
    for perm in permutations(range(4)):
        key = "".join(map(str,perm))
        policies[key] = [policies["two"][j] for j in perm]
    a,b = predict(dev.x,weights)
    picked = {k:select(dev.y,values(a,b,m)) for k,m in policies.items()}
    test = make(root,"test")
    previous = json.loads((HERE/"dialogue_results.json").read_text())
    valid(fingerprint(record(test))==previous["inputs"])
    x,y,known,groups = test.x,test.y,test.known.astype(bool),test.group
    r,s = predict(x,weights)
    methods = {}
    choices = {}
    for k,ms in policies.items():
        z = values(r,s,ms)>=picked[k]["threshold"]/100
        choices[k] = z
        methods[k] = dict(dev=picked[k],all=rates(y,z),seen=rates(y[known],z[known]),
                          new=rates(y[~known],z[~known]),episode=trials(y,z,groups),
                          choices=sha256(np.packbits(z).tobytes()).hexdigest())
    valid(methods["two"]==methods["0123"])
    paired = {key:compare(y,groups,choices["two"],choices[key]) for key in ("pooled","all_train","one","self")}
    perm = {k:dict(ba=methods[k]["all"]["balanced"],threshold=picked[k]["threshold"],
                   perfect=methods[k]["episode"]["perfect"]) for k in policies if k.isnumeric()}
    ge = sum(q["ba"]>=perm["0123"]["ba"] for q in perm.values())
    return dict(methods={k:v for k,v in methods.items() if not k.isnumeric()},
                paired=paired,permutations=perm,at_least_identity=ge,
                pooled_reference=methods["pooled"]["choices"]==previous["methods"]["route_pooled"]["choices"],
                all_reference=methods["all_train"]["choices"]==previous["methods"]["shared"]["choices"])


def main(root,folder,public):
    train,dev = (get(root,split) for split in ("train","dev"))
    w,info = gather(train,folder)
    report = dict(code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in LOCK},fit=info,
                  evaluation=evaluation(w,info,dev,public))
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(p) for p in sys.argv[1:]))
