"""Replay independently using first-hit positions with budget slices and no packed vote codes."""
from hashlib import sha256
import gzip
import json
import gc
from math import lcm
from fractions import Fraction
from pathlib import Path
import resource
import sys
from time import process_time_ns,perf_counter_ns
import numpy as np

from .validator import CAP,NAMES,TRI,SUB,DOM,ORDER,ROOT,load,ensure
from ..student_teacher_crossshare.verify import endpoint
from ..student_teacher_crossstream.replay import TEACHERS,archive,live,families

QUOTAS=np.asarray(CAP)
SIZE=len(NAMES)
ORIGINS=np.repeat(np.tile(np.count_nonzero(QUOTAS,axis=1),6),2)
STEPS=("service_lookup","lookup")
PARTS=("prior","disjoint")


def parse(repo):
    tasks,examples=archive(repo)
    orders=families(tasks)
    dataset={}
    for mode in STEPS:
        for assistant in TEACHERS:
            for key,copies in examples[assistant].items():
                sample=[]
                for _,conversation in sorted(copies.items()):
                    opened=None
                    for kind,obj in live(conversation,mode):
                        if kind=="query":
                            ensure(opened is None)
                            opened=obj
                        else:
                            ensure(opened is not None)
                            sample.append((opened,obj))
                            opened=None
                    ensure(opened is None)
                dataset[mode,assistant,key]=sample
    return dataset,orders


def cold(table,prior,points,body):
    n=len(points)
    for j in range(2):
        marks=[]
        for t in range(3):
            field,loads=endpoint(points,prior[t],j)
            table[:,j,t]+=loads
            marks.append(field)
        lo=0
        for k in range(1,25):
            hi=lo+(k+1)*(k+2)//2
            fused=sum(mat[QUOTAS[lo:hi,t]] for t,mat in enumerate(marks))
            neg,pos=fused[:,:,:,0],fused[:,:,:,1]
            subset=body[:,j::2,lo//4:(hi+3)//4]
            expected=np.unpackbits(subset,axis=2,bitorder="little")[:,:,2*(lo%4):2*(lo%4+hi-lo)]
            # [quota,lane,event] -> [event,lane,quota]
            ensure(np.array_equal(expected[:,:,::2],((neg==0)&(pos>0)).transpose(2,1,0)))
            ensure(np.array_equal(expected[:,:,1::2],(pos*4>neg).transpose(2,1,0)))
            lo=hi
        ensure(lo==len(CAP))


def compare(den,weighted,harm,report):
    bank=report["macro"]
    for level,style in enumerate(("single","dual","triple"),1):
        peak=max(weighted[ORIGINS==level])
        ensure(Fraction(int(peak),den)==Fraction(bank[style]["value"]))
    limit=max(0,max(weighted[SUB]))
    win=(weighted>limit)&TRI
    ensure(int(win.sum())==bank["strict"] and int((win&(harm==0)).sum())==bank["passed"])


def run(repo,path):
    dataset,orders=parse(repo)
    gc.collect()
    fees=json.loads((ROOT.parent/"student_teacher_crossshare/actions.json").read_bytes())["entries"]
    ledger=load("ledger.json")["groups"]
    summary=load("report.json")
    transcript=sha256(b"CBU1")
    by_block=sha256()
    points_seen=0
    steps=0
    with gzip.open(path,"rb") as tape:
        ensure(tape.read(4)==b"CBU1")
        for mode in STEPS:
            for rank in ORDER:
                combined=[]
                for domain in DOM:
                    master=fees[mode+"/"+rank+"/"+domain]
                    blocks=orders[domain] if rank=="forward" else orders[domain][::-1]
                    seq=[]
                    invoice=np.zeros((2,3,2,3,25,6),dtype=np.int64)
                    raw=np.zeros((2,SIZE),dtype=np.int64)
                    harm=np.zeros((2,SIZE),dtype=np.int64)
                    weighted=np.zeros((2,SIZE),dtype=object)
                    denom=1
                    tasks=0
                    for signature,keys in blocks:
                        flag=tape.read(1)
                        transcript.update(flag)
                        y=[]
                        points=[]
                        sizes=[]
                        latest=[[],[],[]]
                        for key in keys:
                            for t,name in enumerate(TEACHERS):
                                roster=dataset[mode,name,key]
                                sizes.append(len(roster))
                                points.extend(point for point,_ in roster)
                                y.extend(q for _,q in roster)
                                latest[t].extend(roster)
                        n=len(points)
                        blob=tape.read(n*2*SIZE//8)
                        transcript.update(blob)
                        src=np.frombuffer(blob,dtype=np.uint8).reshape(n,2,6,SIZE//48)
                        for i in range(2):
                            candidates=[[sample for sig,log in seq if i==0 or sig.isdisjoint(signature)
                                         for sample in log[t]] for t in range(3)]
                            ready=min(map(len,candidates))>=24
                            ensure(ready==bool(flag[0]>>i&1))
                            if ready:
                                cold(invoice[i],candidates,points,src[:,i])
                            else:
                                ensure(not src[:,i].any())
                        step=0
                        subtotal=np.zeros_like(raw)
                        for width in sizes:
                            chunk=src[step:step+width]
                            truth=np.asarray(y[step:step+width])
                            # Bounded by the largest single assistant task. No panel-sized unpack.
                            decisions=np.unpackbits(chunk,axis=3,bitorder="little").reshape(width,2,SIZE)
                            gain=decisions[truth>=2].sum(axis=0,dtype=np.int32)*4
                            gain-=decisions[truth<2].sum(axis=0,dtype=np.int32)
                            subtotal+=gain
                            harm+=gain<0
                            multiplier=lcm(denom,width)
                            if multiplier!=denom:
                                weighted*=multiplier//denom
                            denom=multiplier
                            weighted+=gain.astype(object)*(denom//width)
                            tasks+=1
                            step+=width
                        ensure(step==n)
                        by_block.update(subtotal.astype("<i4").tobytes())
                        raw+=subtotal
                        points_seen+=n
                        seq.append((signature,latest))
                    combined.append((tasks,denom,weighted,harm))
                    for i,part in enumerate(PARTS):
                        tag="/".join((mode,rank,part,domain))
                        ensure(invoice[i].tolist()==master["charges"][part])
                        b=np.stack((raw[i],harm[i])).astype("<i4").tobytes()
                        ensure(sha256(b).hexdigest()==ledger[tag]["digest"])
                        compare(tasks*denom,weighted[i],harm[i],summary["groups"][tag])
                        steps+=SIZE
                l=lcm(*(d for _,d,_,_ in combined))
                full=sum((l//d)*w for _,d,w,_ in combined)
                lost=sum(h for _,_,_,h in combined)
                mass=sum(n for n,_,_,_ in combined)
                for i,part in enumerate(PARTS):
                    tag="/".join((mode,rank,part,"all"))
                    compare(mass*l,full[i],lost[i],summary["groups"][tag])
        ensure(not tape.read(1))
    ensure(transcript.hexdigest()==load("actions.json")["digest"])
    ensure(by_block.hexdigest()==summary["family_digest"])
    return dict(actions=points_seen*2*SIZE,counts=steps,trace=transcript.hexdigest(),
                family=by_block.hexdigest(),files={f:sha256((ROOT/f).read_bytes()).hexdigest() for f in
               ("ledger.json","report.json","actions.json","audit.py","validator.py")})


if __name__=="__main__":
    ensure(len(sys.argv)==4)
    start=process_time_ns(),perf_counter_ns()
    out=run(Path(sys.argv[2]),Path(sys.argv[3]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(dict(ns=[process_time_ns()-start[0],perf_counter_ns()-start[1]],
                                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),file=f)
    print(json.dumps(out,sort_keys=True,indent=2))
