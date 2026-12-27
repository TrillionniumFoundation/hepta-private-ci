"""Numeric end of the acquisition trial. This process does not need future labels or paid columns."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys

from agentd_hia import check, mapped, PIN

names=("wheat-seeds","sonar")
roles=("perceive","remember","predict","control","local_credit","verify","read_gate")
thresholds=tuple((1<<(4*(j+1)))-1 for j in range(8))
offset=131072


def encode(obj):
    return (json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()


def pin(data):
    return hashlib.sha256(data).hexdigest()


def put(path,obj):
    with path.open("xb") as f:
        f.write(encode(obj))
        f.flush()
        os.fsync(f.fileno())


def neighbors(bank,x):
    dist=[(sum(abs(a-b) for a,b in zip(row,x)),i) for i,(row,_) in enumerate(bank)]
    best=sorted(dist)[:7]
    labels=[bank[i][1] for _,i in best]
    votes=Counter(labels)
    act=min(votes,key=lambda k:(-votes[k],k))
    return act,votes[act],int(labels[0]==act),best[-1][0]


def prepare(src,ops,tally):
    bank=src["bank"]
    width=src["width"]
    cut=width//2
    check(len(bank)>=7 and all(len(x)==width for x,y in bank+src["a"]+src["b"]),"bank columns")
    check(len(src["c"])==42 and all(len(x)==cut for x in src["c"]),"future visibility")
    def kernel(key,want,*args):
        result=ops[key](*args)
        check(result==want,"HIA "+key)
        tally[key]+=1
        return result
    radius=sorted(neighbors(bank,x[:cut])[-1] for x,_ in src["a"])
    median=radius[(len(radius)-1)//2]
    def cheap(x):
        y,v,s,r=neighbors(bank,x)
        group=kernel("perceive",4*v+2*s+int(r>median),v,s,r,median)
        return y,group
    def accumulate(seq):
        memory=[0]*32
        for x,y in seq:
            lite,g=cheap(x[:cut])
            full=neighbors(bank,x)[0]
            delta=1+((lite!=full)<<48)+((full==y!=lite)<<16)+((lite==y!=full)<<32)
            memory[g]=kernel("remember",memory[g]+delta,memory[g],lite,full,y)
        return memory
    def score(memory,mask):
        total=offset
        for i,v in enumerate(memory):
            n,w,l=[(v>>j)&65535 for j in (0,16,32)]
            act=(mask>>i)&1
            total=kernel("predict",total+act*(16*(w-l)-n),total,v,act)
        return total
    a,b=accumulate(src["a"]),accumulate(src["b"])
    level=0
    scores=[score(a,m) for m in thresholds]
    for i in range(1,8):
        best=max(range(i+1),key=lambda j:scores[j])
        level=kernel("control",best,level,scores[level],i,scores[i])
    parent=thresholds[level]
    proposal=0
    for i,v in enumerate(a):
        n,w,l=[(v>>j)&65535 for j in (0,16,32)]
        old=(parent>>i)&1
        gain=16*(w-l)-n
        target=int(gain>0) if gain else old
        proposal|=kernel("local_credit",target,n,w,l,old,0)<<i
    old,new=score(b,parent),score(b,proposal)
    chosen=kernel("verify",proposal if new>old else parent,parent,old,proposal,new)
    record=dict(median=median,level=level,parent=parent,proposal=proposal,chosen=chosen,
                scores_B=[old-offset,new-offset],training=[len(a_) for a_ in (bank,src["a"],src["b"])],
                paid_width=width-cut)
    remaining=len(src["c"])*(width-cut)
    def ticket(i):
        nonlocal remaining
        y,g=cheap(src["c"][i])
        n=kernel("read_gate",((chosen>>g)&1)*(width-cut),chosen,g,width-cut,remaining)
        remaining-=n
        return [i,g,y,n]
    return record,ticket


def freeze(visible,ops):
    src=json.loads(visible.read_bytes())
    check(sorted(src)==sorted(names),"tables")
    count=Counter()
    bank,steps={},{}
    for name in names:
        bank[name],steps[name]=prepare(src[name],ops,count)
    lock=dict(package=PIN,visible=pin(visible.read_bytes()),policy=bank,fit_calls=dict(count),
              code=pin(Path(__file__).read_bytes()))
    return lock,count,steps


def main(folder,visible,path):
    owned=[]
    try:
        ops=mapped(folder,owned)
        lock,_,_=freeze(visible,ops)
        put(path,lock)
    finally:
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
