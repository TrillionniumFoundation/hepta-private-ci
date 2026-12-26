"""Locked trajectory sampler and action generator. Local rules only see the current model records."""
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_headfusion import choose as f

s,c,z,check=f.s,f.c,f.z,f.check
HERE=Path(__file__).parent
TRIALS=64
TAGS=("original","groups","order","both")
ARMS=("pooled","equal","slots")
FILES=("PLAN.md","choose.py","score.py","test_choose.py","../student_teacher_headfusion/selection.json",
       "../student_teacher_gramspace/axes.cc","../student_teacher_gramspace/core.py")


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def draws(seed,index):
    def shuffle(tag,items):
        r=random.Random(seed+b"/headorder/"+str(index).encode()+b"/"+tag)
        a=list(items)
        r.shuffle(a)
        return a
    base=[j%4 for j in range(24)]
    fresh=shuffle(b"owners",base)
    original=(list(range(3)),list(range(72)))
    changed=(shuffle(b"teachers",original[0]),shuffle(b"slots",original[1]))
    return [[base,*original],[fresh,*original],[base,*changed],[fresh,*changed]]


def allocation(seed):
    return [draws(seed,0)[0]]+[cond for j in range(TRIALS) for cond in draws(seed,j)[1:]]


def data(seed):
    line=seed.read_text()
    key=bytes.fromhex(line)
    check(len(key)==32 and line==key.hex()+"\n")
    return allocation(key)


def changes(moment,slots,groups,teachers,order):
    check(sorted(groups)==[i for i in range(4) for _ in range(6)])
    check(sorted(order)==list(range(72)) and sorted(teachers)==[0,1,2])
    owner=np.asarray(groups,dtype=np.uint8)[np.asarray(slots)-1]
    start=moment[:,teachers[0]]
    boot=np.stack([start[owner==i].sum(axis=0) for i in range(4)])
    delta=np.concatenate([(moment[:,teachers[(t+1)%3]]-moment[:,teachers[t]])[order] for t in range(3)])
    single=np.vstack([start.sum(axis=0),delta])
    branch=np.vstack([boot,delta])
    route=np.asarray([0,1,2,3,*list(owner[order])*3],dtype=np.uint8)
    check(max(abs(single).max(),abs(branch).max())<32768)
    return single.astype("<i2"),branch.astype("<i2"),route,np.bincount(owner)


def fit(lib,records,route,k):
    out,_,_=c.play(lib,"dense",k,records,route)
    check(np.isin(out["code"][:,5],[-2,-3,0]).all())
    return out["q"][:,5].astype(np.int64),[int((out["code"][:,5]==i).sum()) for i in (-2,-3,0)]


def replay(lib,moment,slots,features,args):
    single,branch,route,weights=changes(moment,slots,*args)
    common,count=fit(lib,single,np.zeros(217,dtype=np.uint8),1)
    heads,used=fit(lib,branch,route,4)
    current=branch[:4].astype(np.int64)
    local=heads[:4].copy()
    global_row=single[0].astype(np.int64)
    check(np.array_equal(global_row,current.sum(axis=0)))
    models=[]
    for i,who in enumerate(route[4:],1):
        current[who]+=branch[i+3]
        global_row+=single[i]
        check(np.array_equal(global_row,current.sum(axis=0)))
        local[who]=heads[i+3]
        models.append([common[i],local.sum(axis=0),weights@local])
    check(np.array_equal(local,heads[:4]) and np.array_equal(current,branch[:4]))
    a=np.array(models,dtype=np.int64)
    actions=f.decide(features,a.reshape(-1,z.N)).reshape(216,3,850)
    return actions,z.hasharray(a),count,used


def run(repo,output):
    start=s.clock.now()
    masks=data(HERE/"seed.txt")
    previous=json.loads((f.HERE/"selection.json").read_bytes())
    check(previous["files"]==f.files())
    _,workers,slots=s.t.dataset(repo)
    check(json.loads((s.HERE/"stream.json").read_bytes())["slots"]==s.t.root(slots))
    moment=np.asarray([[workers[i].moments[n,t] for t in range(3)] for n,i in enumerate(slots)],dtype=np.int64)
    x,panels=f.project(repo)
    check(panels==previous["panels"] and z.hasharray(x)==previous["public"])
    init=s.clock.timing(start)
    tick=s.clock.now()
    hashmodel=sha256()
    hashvote=sha256()
    counts=np.zeros((2,3),dtype=np.int64)
    with TemporaryDirectory() as tmp,output.open("xb") as sink:
        lib,build=c.build(Path(tmp))
        compile_time=s.clock.timing(tick)
        tick=s.clock.now()
        for spec in masks:
            acts,signature,a,b=replay(lib,moment,slots,x,spec)
            hashmodel.update(bytes.fromhex(signature))
            counts+=np.asarray([a,b])
            raw=acts.tobytes()
            hashvote.update(raw)
            sink.write(raw)
    check(output.stat().st_size==len(masks)*216*3*850)
    return dict(files=files(),kernel=build,draws=s.t.root(masks),actions=hashvote.hexdigest(),methods=ARMS,
                scenarios=TAGS,unit=TRIALS,models=hashmodel.hexdigest(),coverage=counts.tolist()),dict(
                prepare=init,compile=compile_time,train=s.clock.timing(tick),total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==4)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
