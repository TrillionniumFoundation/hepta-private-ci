"""Cross-check the sparse matrices against direct set operations and Python integer rankings."""
from collections import defaultdict
from pathlib import Path
from random import Random
from types import SimpleNamespace
import sys

from intent_fit import data,candidates,VIEWS,DOMAINS,Pair,MISSING
from batch_fit import COPY,Q
from room_data import check,digest,encode
from site_data import HERE,read


def direct(d,training,v,r,x,exclude):
    groups=defaultdict(dict)
    for old,s in zip(training,v,strict=True):
        if exclude and old.task==r.task:
            continue
        numerator=len(s&x)
        denominator=len(s|x)
        j=(2*numerator*Q+denominator)//(2*denominator)
        order=old.y if len(old.y)>1 else ()
        if 2<=old.n<=12 and order==(5+d,)*old.n:
            order=COPY
            if not 2<=r.n<=12:
                continue
        line=groups[order]
        line[old.task]=max(j,line.get(old.task,0))
    other=max(groups.pop(()).values())
    def best(k):
        table=[]
        for order,owners in groups.items():
            if len(owners)>=k:
                table.append((sum(sorted(owners.values(),reverse=True)[:k])-k*other,order))
        table.sort(reverse=True)
        if not table or (len(table)>1 and table[0][0]==table[1][0]):
            return MISSING,()
        return table[0]
    return best(2),best(1)


def suite(api,d,train,values,held,queries,step):
    n=0
    for same in (False,True):
        examples=train if same else held
        feature=values if same else queries
        chosen=list(range(0,len(examples),max(1,len(examples)//step)))[:step]
        if same:
            # Move queries to the front so calibration visits this subpanel.
            ranked=chosen+[i for i in range(len(train)) if i not in chosen]
            inventory=[train[i] for i in ranked]
            inputs=[values[i] for i in ranked]
        else:
            inventory,inputs=train,values
        cases=[examples[i] for i in chosen]
        xs=[feature[i] for i in chosen]
        multi,one,reuse,_=candidates(d,inventory,cases,inputs,xs,api,same)
        for index,(r,x) in enumerate(zip(cases,xs,strict=True)):
            upper,first=direct(d,train,values,r,x,same)
            check(upper==multi[index] and first==one[index],"integer ranking by task")
            if same:
                check(direct(d,train,values,r,x,False)[0]==reuse[index],"training leakage diagnostic")
            n+=1
    return n


def tiny(path):
    rng=Random(73513)
    api=Pair(path)
    n=0
    def gen(i):
        y=rng.choice([(),(1,),(5,)*2,(5,)*3,(2,3),(6,5)])
        return SimpleNamespace(y=y,task=i,n=rng.choice([0,1,2,3,12,13]))
    for _ in range(20):
        training=[gen(i//5) for i in range(100)]
        for i in range(0,100,5):
            training[i].y=()
        held=[gen(50+j//5) for j in range(23)]
        def terms():
            return frozenset(["0"]+[str(k) for k in range(1,8) if rng.random()<0.5])
        a=[terms() for row in training]
        b=[terms() for row in held]
        n+=suite(api,0,training,a,held,b,23)
    return dict(rows=n,api=api.report())


def actual(path,folder):
    api=Pair(path)
    counts={}
    for d,name in enumerate(DOMAINS):
        rows,x,_=data(folder,d,True)
        targets,y,_=data(folder,d,False)
        counts[name]={key:suite(api,d,rows,x[key],targets,y[key],32) for key in VIEWS}
    return dict(rows=counts,api=api.report())


if __name__=="__main__":
    args=list(map(Path,sys.argv[1:]))
    sys.stdout.buffer.write(encode(tiny(*args) if len(args)==1 else actual(*args)))
