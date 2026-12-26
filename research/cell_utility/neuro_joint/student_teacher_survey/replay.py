"""Arithmetic boundary cases plus every available contiguous pair history from the exposed archive."""
from collections import Counter
from hashlib import sha256
from math import comb
from pathlib import Path
import json
import sys

from . import device as d
from . import verify as v
from ..student_teacher_slope import replay as old

HERE,np,t,check=d.HERE,d.np,d.t,d.check
FILES=("PLAN.md","POWER.md","contrast.json","gate.json","validation.json","receiver.cc","device.py",
       "test_device.py","replay.py","test_replay.py","../student_teacher_slope/replay.py",
       "../student_teacher_slope/device.cc","../student_teacher_slope/results.json",
       "../student_teacher_likelihood/device.cc","../student_teacher_duo/selection.json")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def reverse(dll,packet):
    words=np.frombuffer(packet,dtype="<i2",count=20825)
    seen={}
    index={}
    combinations=0
    for c in range(48):
        for b in range(c+1):
            for a in range(b+1):
                rank=a+comb(b+1,2)+comb(c+2,3)
                for tag in range(4):
                    i=a+int(tag==0)+comb(b+1+int(tag<2),2)+comb(c+2+int(tag<3),3)
                    check(i==dll.key_for(rank,tag))
                    seen[rank,tag]=int(words[i])+1070
                    index.setdefault(i,(rank,tag))
                    combinations+=1
    check(len(seen)==combinations==78400 and len(index)==20825)
    chosen={int(word)+1070:index[i] for i,word in enumerate(words)}
    check(len(chosen)==2059)
    return seen,chosen


def alternatives(kind,packet):
    if kind=="positive":
        return [int(j>1070) for j in range(2141)],(1,0)
    values,centers,_=v.unpack(packet)
    return values,centers


def edges(grouped,labels,centers):
    a,b=centers
    seen={labels[w]:signal for w,signal in grouped.items()}
    terms=[((a-x)*(y-b),left,right) for x,left in seen.items() for y,right in seen.items()]
    return min(terms),max(terms)


def possible(n,low,high,cuts):
    check(low<high)
    points={0,n}
    for target in cuts:
        k=-((low*n-target)//(high-low))
        points.update(x for x in (k-1,k) if 0<=x<=n)
    return sorted(points)


def lookup(score,cuts):
    return 90 if score>=cuts[1] else 75 if score>=cuts[0] else 0


def synthetic(dll,packet,kind,registry,contrast,plans,moves):
    labels,centers=alternatives(kind,contrast)
    left,right=edges(moves,labels,centers)
    low,high=left[0],right[0]
    cases=Counter()
    timing={}
    digest=sha256()
    for (n,k,drop),blob in registry.items():
        row=plans["prices"][str(n)]["application"][str(k)][str(drop)]
        cuts=row["cuts"]
        for j in possible(n,low,high,cuts):
            ranks,tags=zip(*(list(left[1:])*(n-j)+list(right[1:])*j),strict=True)
            fields=d.observation(ranks,tags)
            got,total=d.recommend(dll,packet,registry,(n,k,drop),blob,fields,drop,True)
            expected=low*(n-j)+high*j
            check(total==expected and got==lookup(expected,cuts))
            cases[got]+=1
            digest.update(bytes([got])+total.to_bytes(8,"little",signed=True))
            if j==n and k==16384 and drop==0:
                trials=[]
                for _ in range(9):
                    tick=t.start()
                    for _ in range(8):
                        result=d.recommend(dll,packet,registry,(n,k,drop),blob,fields,drop,True)
                        check(result==(got,total))
                    trials.append(t.elapsed(tick))
                timing[n]=trials
    return dict(counts=dict(cases),digest=digest.hexdigest(),levels=[low,high]),timing


def recorded(dll,packet,registry,labels,centers,seen,ranks,tags,plans):
    nperiod=len(ranks)//64
    check(nperiod==104 and ranks.shape==tags.shape==(nperiod*64,48))
    a,b=centers
    response={}
    for n in (16,64):
        plan=plans["prices"][str(n)]["application"]["4096"]["0"]
        cfg=registry[n,4096,0]
        history=[]
        for start in range(0,nperiod+1-n):
            indices=(np.arange(start,start+n)*64)[:,None]+np.array([31,32])
            rows=indices.reshape(-1)
            visible=[labels[seen[int(rank),int(tag)]] for rank,tag in zip(ranks[rows,0],tags[rows,0],strict=True)]
            value=sum((a-x)*(y-b) for x,y in zip(visible[::2],visible[1::2],strict=True))
            expected=lookup(value,plan["cuts"])
            for endpoint in range(48):
                fields=d.observation(ranks[rows,endpoint],tags[rows,endpoint])
                active=d.recommend(dll,packet,registry,(n,4096,0),cfg,fields,0,True)
                check(active==(expected,value))
            history.append((expected,value))
        matches=[x for y,x in history]
        response[n]=dict(periods=n,overlapping=len(history),nodes=48,
                         recommendations=dict(Counter(y for y,x in history)),low=min(matches),high=max(matches))
    return response


def after(dll,base,packet,ranks,tags):
    r=old.r
    adapters,_,_=r.bind(dll,base,packet,json.loads((r.HERE/"selection.json").read_bytes()))
    sender=adapters["duo"]
    earlier=old.prior.read("slope","results")
    valid=np.ones_like(tags)
    results={}
    for key in (0,75,90):
        cfg=d.policy(key)
        name="never" if key==0 else d.g.FROZEN[key]
        check(earlier["packets"][name]==t.metadata(packet+cfg))
        need,act=d.d.baseline.apply(sender,cfg,ranks,tags,valid)
        check((need==need[:,:1]).all() and ((need==2)==(act==2)).all())
        x,y,z=ranks.copy(),tags.copy(),valid.copy()
        x[need==0]=65535
        y[need==0]=255
        z[need==0]=0
        second,again=d.d.baseline.apply(sender,cfg,x,y,z)
        check(np.array_equal(need,second) and np.array_equal(act,again))
        results[key]=dict(hash=sha256(need[:,0].tobytes()).hexdigest(),wire=int((need[:,0]>0).sum())*145,
                          active=int((need[:,0]==2).sum()))
    return results


def run(base,packet,raw):
    files=identity()
    start=t.start()
    check(v.read("validation")["source"]==files["gate.json"])
    contrast=bytes.fromhex(v.read("contrast")["packet"])
    record=v.read("gate")
    begin=old.r.prior.archive.t.a.TRAIN
    ranks,tags,_,_=old.r.group.visible(raw)
    ranks,tags=ranks[begin:],tags[begin:]
    check(sha256(packet).hexdigest()==v.read("../student_teacher_duo/selection")["packet"]["digest"])
    output={}
    repeats={}
    with d.compiled() as (dll,meta):
        seen,keys=reverse(dll,packet)
        for kind,plans in record["records"].items():
            registry=d.roster(record,contrast,kind)
            labels,centers=alternatives(kind,contrast)
            edge,repeats[kind]=synthetic(dll,packet,kind,registry,contrast,plans,keys)
            history=recorded(dll,packet,registry,labels,centers,seen,ranks,tags,plans)
            output[kind]=dict(registered=len(registry),corners=edge,exposed=history)
        methods=after(dll,base,packet,ranks,tags)
    check(identity()==files)
    return dict(files=files,sets=output,after=methods,compiler=meta,rank_tag=len(seen),steps=len(keys)),dict(
        total=t.elapsed(start),repeats=repeats,batch=8)


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
