"""Integer local credit on paired method predictions, with a separate arithmetic cross-check."""
from collections import Counter
from pathlib import Path
import json
import os
import random
import sys

from quarter_bare import mapped
from sense_prepare import check,digest

IMAGE="55f45f1b593edc2064acf116d418e85fa99f0c8b44ec6bbbd66f0626b036ef6d"
BAD=2**64-1
CELLS=384
BIAS=33


def pack(n,v):
    check(0<=n<=65535 and 0<=v+BIAS*n<=64*n,"stats")
    return n+65536*(v+BIAS*n)


def unpack(state):
    n=state&65535
    return n,state//65536-BIAS*n


def group(scores,age,k):
    top=sorted(scores,reverse=True)
    label=scores.index(top[0])
    band=min(15,(top[0]-top[1])//64)
    depth=int(age>1)+int(age>2)+int(age>4)
    return 128*label+8*band+2*depth+int(k>1)


def choice(parent,child):
    n,u=unpack(parent)
    m,v=unpack(child)
    return int(n*v+32*u>0)+2*int(u>0)+4*int(v>0)


class Native:
    def __init__(self,folder):
        self.fds=[]
        self.calls=Counter()
        try:
            self.api=mapped(folder,IMAGE,"dialogue",self.fds)
        except Exception:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def call(self,k,*args):
        fn=self.api["talk_"+k]
        check(len(args)==len(fn.argtypes) and all(0<=i<=BAD for i in args),"interface")
        x=fn(*args)
        check(x!=BAD,"kernel "+k)
        self.calls[k]+=1
        return x

    def identify(self,scores,age,k):
        x=self.call("group",*scores,age,k)
        check(x==group(scores,age,k),"integer confidence buckets")
        return x

    def vote(self,table,g):
        base,parent,child=table[0],table[1+g//8],table[49+g]
        parent=parent or base
        q=self.call("predict",parent,child)
        check(q==choice(parent,child),"partial pooling")
        return q

    def add(self,table,g,f,p):
        credit=self.call("credit",int(f),int(p))
        d=32*(int(p)-int(f))-1
        check(credit==d+BIAS,"credit price")
        for i in (0,1+g//8,49+g):
            n,u=unpack(table[i])
            table[i]=self.call("memory",table[i],credit)
            check(table[i]==pack(n+1,u+d),"local history")
        return d


def exercise(api):
    rng=random.Random(241225)
    seen=set()
    for first in range(1025):
        for second in {0,1024-first,(1024-first)//2,min(first,1024-first)}:
            for age in (1,2,3,5):
                for k in (1,2):
                    seen.add(api.identify([first,second,1024-first-second],age,k))
    for label in range(3):
        for band in range(16):
            q=(1024-(band*64+32))//3
            vec=[q]*3
            vec[label]=1024-2*q
            for age in (1,2,3,5):
                for k in (1,2):
                    seen.add(api.identify(vec,age,k))
    check(seen==set(range(CELLS)),"context coverage")
    for _ in range(65536):
        m=rng.randrange(65536)
        n=rng.randint(max(1,m),65535)
        v=rng.randint(-33*m,31*m)
        u=v+rng.randint(-33*(n-m),31*(n-m))
        p,c=pack(n,u),pack(m,v)
        check(api.call("predict",p,c)==choice(p,c),"random vote")
    table=[0]*(49+CELLS)
    for i in range(65535):
        api.add(table,i%CELLS,i%2==0,i%3==0)
    for i in (0,1,3,5,1024):
        for j in ((0,) if i==0 else (0,1,11,65535)):
            check(api.call("act",int(j>0),i,j)==j,"delivery")
    invalid=dict(group=[(0,0,0,1,1),(0,1024,2,0,1),(0,0,1025,0,1),(0,1024,0,1,0),(0,1024,0,1025,1)],
                 memory=[(65535,0),(0,33),(65536,0),(BAD,0)],credit=[(2,1),(0,2)],
                 predict=[(0,0),(1,2),(1,65537),(65537,1),(BAD,BAD)],
                 act=[(0,1,1),(1,0,1),(1,1,65536),(1,1,0),(2,1,1)])
    for name,items in invalid.items():
        for args in items:
            check(api.api["talk_"+name](*args)==BAD,"refusal "+name)
    return dict(contexts=len(seen),calls=dict(api.calls),invalid=sum(map(len,invalid.values())),
                code=IMAGE,source=digest(Path(__file__)))


if __name__=="__main__":
    api=Native(Path(sys.argv[1]))
    try:
        print(json.dumps(exercise(api),sort_keys=True,indent=2))
    finally:
        api.close()
