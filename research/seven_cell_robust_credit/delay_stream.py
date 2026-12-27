"""Bounded delayed lag pairs and exact linear-time changes of the cross sum."""
from collections import deque
from datetime import date
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

from artifact_set import sealed_load
from daycenter import BAD, Kernel, MAX, Q, distance, scalar, train
from delay_cycle import CASES, key, locks, measure, parse, verify
from delay_review import combine
from delayed_memory import memory
from fremont_daily import check, fingerprint, wire

HERE=Path(__file__).resolve().parent


class Blend:
    def __init__(self,native):
        raw=(HERE/"dayblend.json").read_bytes()
        check(sha256(raw).hexdigest()=="ddebaa92a274e29aa7169ac45be5376f4bf6683e189554a4f341f1d83947491f")
        check(raw==(native/"manifest.json").read_bytes())
        item=json.loads(raw)["artifacts"]["dayblend"]
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        self.keep=[]
        self.op=sealed_load(native/"dayblend.so",item,self.keep,{"dayblend":5})["dayblend"]
        self.calls=0

    def __call__(self,m,d,x,t,prior):
        check(1<=m<=28 and 0<=d<=m*MAX and 0<=x<=m*MAX and d<=t<=m*m*MAX and 0<=prior<=Q*MAX)
        out=self.op(m,d,x,t,prior)
        check(out<=Q*MAX)
        self.calls+=1
        return out


class Pairs:
    def __init__(self):
        self.q=deque()
        self.gap=self.cross=0

    def change(self,a,b):
        return abs(a-b)+sum(abs(a-y)+abs(x-b) for _,x,y in self.q)

    def step(self,day,old,x):
        q=self.q
        while q and q[0][0]<=day-28:
            _,a,b=q.popleft()
            self.cross-=self.change(a,b)
            self.gap-=abs(a-b)
        if old is not None:
            self.cross+=self.change(old,x)
            self.gap+=abs(old-x)
            q.append((day,old,x))
        if not q:
            check(self.gap==self.cross==0)
            return None
        return len(q),self.gap,sum(abs(x-y) for _,_,y in q),self.cross


def stream(batch):
    calendar={}
    groups=[Pairs() for _ in range(48)]
    last=-1
    for d,xs,_ in batch:
        day=date.fromisoformat(d).toordinal()
        check(day>last)
        last=day
        earlier=calendar.pop(day-7,{})
        calendar={k:v for k,v in calendar.items() if k>day-7}
        current={}
        rows=[]
        for h,g,x in xs:
            check(h not in current and h==g%24)
            current[h]=x
            rows.append(groups[g].step(day,earlier.get(h),x))
        calendar[day]=current
        check(len(calendar)<=7)
        yield rows


def inputs(ab,c):
    verify(ab,"AB")
    verify(c,"C")
    locked=locks()
    results=combine("score")
    check(results["lock"]==fingerprint(locked))
    for s,y in CASES:
        n=key(s,y,"")
        test=results["cases"][n]
        if not test["available"]:
            continue
        (a,ma),(b,mb),(data,mc)=[parse(folder/(n+p+".csv"),s,y,p)
                                  for folder,p in zip([ab,ab,c],"ABC",strict=True)]
        entry=locked["cases"][n]
        check([ma,mb,mc]==[entry["a"],entry["b"],test["c"]])
        fitted=train(a+b)
        check(entry["fit"]==fingerprint([train(a),fitted]))
        visible=[(day,xs,None) for day,xs,_ in data]
        yield n,fitted,visible,data,test["scores"]


def decide(long,blend,fitted,batch,method):
    check(method in ("L","direct","stream","blend"))
    if method=="L":
        history=(None for _ in batch)
    elif method=="direct":
        history=memory(batch,28)
    else:
        history=stream(batch)
    choices={}
    for (day,xs,_),short in zip(batch,history,strict=True):
        ranking=[]
        for i,(h,g,x) in enumerate(xs):
            r=fitted[g]
            score=long(r[0],r[1],distance(r,x),r[2],4097) & 0xffffffff
            if short and short[i]:
                if method=="blend":
                    score=blend(*short[i],score)
                else:
                    m=short[i][0]
                    recent=long(*short[i],4097) & 0xffffffff
                    score=(16*score+m*recent)//(16+m)
            ranking.append((-score,h))
        choices[day]=sorted(h for _,h in sorted(ranking)[:len(xs)//4])
    return choices


def exact(m,d,x,t,prior):
    if not (1<=m<=28 and 0<=prior<=Q*MAX):
        return BAD
    other=scalar(m,d,x,t,4097)
    if other==BAD:
        return BAD
    return (m*(other & 0xffffffff)+16*prior)//(m+16)


def qualify(blend):
    valid=rejected=0
    for n in (0,1,2,7,14,20,28,29,BAD):
        a=min(n,29)*MAX
        b=min(n,29)*a
        for d,x,t,p in product([0,1,a,a+1,BAD],[0,1,a,a+1,BAD],[0,1,a,b,b+1,BAD],
                               [0,1,Q*MAX-1,Q*MAX,Q*MAX+1,BAD]):
            v=exact(n,d,x,t,p)
            check(blend.op(n,d,x,t,p)==v)
            if v==BAD:
                rejected+=1
            else:
                valid+=1
    rng=random.Random(240328)
    for _ in range(16384):
        n=rng.randint(1,28)
        d=rng.randint(0,n*MAX)
        args=(n,d,rng.randint(0,n*MAX),rng.randint(d,n*n*MAX),rng.randint(0,Q*MAX))
        check(blend.op(*args)==exact(*args))
        valid+=1
    # A gap exceeding a week and a month, zeros, ties and a maximal shift.
    demo=[(date.fromordinal(730000+i).isoformat(),
           [(h,h+24*int(date.fromordinal(730000+i).weekday()>4),rng.choice([0,0,1,MAX]))
            for h in range(24) if rng.randrange(4)],None) for i in range(180) if not 48<i<97]
    check(list(stream(demo))==list(memory(demo,28)))
    return dict(valid=valid,rejected=rejected,synthetic_days=len(demo))


def run(native,other,ab,c):
    long=Kernel(native)
    blend=Blend(other)
    edges=qualify(blend)
    cases={}
    actual=0
    for n,fit,visible,data,expected in inputs(ab,c):
        direct=list(memory(visible,28))
        check(direct==list(stream(visible)))
        count=0
        for (_,xs,_),recent in zip(visible,direct,strict=True):
            for (_,g,x),obs in zip(xs,recent,strict=True):
                if not obs:
                    continue
                r=fit[g]
                prior=scalar(r[0],r[1],distance(r,x),r[2],4097)&0xffffffff
                check(blend(*obs,prior)==exact(*obs,prior))
                count+=1
        actual+=count
        for mode in ("L","direct","stream","blend"):
            picks=decide(long,blend,fit,visible,mode)
            test=measure(data,picks)
            check(test==expected["auto" if mode=="L" else "auto.28.16"])
        cases[n]=dict(days=len(visible),nonempty=count,labels=test["labels"])
    check(blend.calls==actual*2)
    check(long.calls==sum(4*v["labels"]+2*v["nonempty"] for v in cases.values()))
    return dict(cases=cases,edges=edges,long_calls=long.calls,blend_calls=blend.calls,
                total_calls=long.calls+blend.calls+edges["valid"]+edges["rejected"])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
