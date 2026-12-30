"""Small-domain constrained coloring on cost-reduced graphs."""
from mq_increment_propagate import *
from functools import lru_cache
from collections import Counter
import random

class CP:
    def __init__(self,F,k,budget,omit=(),fixed=(),seed=1):
        self.F=F;self.k=k;self.budget=budget;self.rng=random.Random(seed)
        self.nodes=0;self.dead=0;self.timeout=False
        H=F.G;self.orig=H
        assignment=(1<<len(H))-1
        self.anchors=list(b.bits(clique(H,assignment)))
        self.pal=(1<<k)-1
        self.var=[self.pal]*len(H)
        for c,i in enumerate(self.anchors):self.var[i]=1<<c
        self.terms=[];self.base=0;self.omit=omit
        for t,m in enumerate(F.slots):
            need=F.weight(m);self.base+=need
            if need==m.bit_count() or t in omit:continue
            vertices=tuple(b.bits(m))
            witness=tuple(b.bits(F.cache[m]))
            self.terms.append((vertices,witness,need,t))
        self.terms.sort(key=lambda e:(e[2],len(e[0])))
        self.edges=[list(b.bits(x)) for x in H]
        self.keys=[[] for _ in H]
        for j,(members,_,quota,t) in enumerate(self.terms):
            for v in members:self.keys[v].append(j)
        self.degree=[len(y) for y in self.edges]
        self.universe=(1<<(1<<k))-1
        bucket=[0]*(k+1);column=[0]*k
        for mask in range(1<<k):
            z=1<<mask;bucket[mask.bit_count()]|=z
            for c in b.bits(mask):column[c]|=z
        for c in range(1,k+1):bucket[c]|=bucket[c-1]
        self.upto=bucket;self.column=column
        self.hit=[0]*(1<<k)
        for v in range(1,len(self.hit)):
            x=v&-v
            self.hit[v]=self.hit[v^x]|column[x.bit_length()-1]
        self.subsets=[self.universe^self.hit[self.pal^m] for m in range(1<<k)]

    def prop(self,d):
        while True:
            start=d.copy()
            for i,m in enumerate(d):
                if not m:return None
                if not m&(m-1):
                    for v in self.edges[i]:
                        d[v]&=~m
                        if not d[v]:return None
            # Every vertex needs a palette hit. Every minimum palette must
            # appear on the representative clique and hence lie in its union.
            spent=0;state=[]
            for vertices,witness,need,t in self.terms:
                sat=0;domain=0
                for i in witness:domain|=d[i]
                possible=self.upto[min(self.k,need+self.budget)]
                for v in vertices:
                    x=d[v]
                    possible&=self.hit[x]
                    if not x&(x-1):sat|=x
                possible&=self.subsets[domain]|(self.universe^self.upto[need])
                cost=max(need,sat.bit_count())
                if not possible:return None
                while not (possible&self.upto[cost]):cost+=1
                spent+=cost-need
                if spent>self.budget:return None
                state.append((possible,cost,sat))
            for j,(vertices,witness,need,t) in enumerate(self.terms):
                possible,cost,sat=state[j]
                allowed=possible&self.upto[min(self.k,cost+self.budget-spent)]
                if not allowed:return None
                union=sum(1<<c for c in range(self.k) if self.column[c]&allowed)
                for v in vertices:
                    d[v]&=union
                    if not d[v]:return None
                if cost==need and spent==self.budget:
                    for v in vertices:
                        support=0
                        for u in witness:
                            if not (self.orig[v]>>u)&1:support|=d[u]
                        d[v]&=support
                        if not d[v]:return None
                    if not allowed&(allowed-1):
                        required=allowed.bit_length()-1
                        for c in b.bits(required):
                            owners=[v for v in witness if d[v]&(1<<c)]
                            if not owners:return None
                            if len(owners)==1:d[owners[0]]=1<<c
            if d==start:return state

    def solve(self,cap):
        self.nodes=0;self.timeout=False
        def search(d):
            if self.nodes>=cap:
                self.timeout=True;return None
            self.nodes+=1
            state=self.prop(d)
            if state is None:return None
            left=[i for i,x in enumerate(d) if x&(x-1)]
            if not left:return [x.bit_length()-1 for x in d]
            v=min(left,key=lambda i:(d[i].bit_count(),-len(self.keys[i]),-self.degree[i],self.rng.random()))
            def penalty(c):
                bit=1<<c
                return (sum(not state[j][2]&bit for j in self.keys[v]),
                        sum(bool(d[i]&bit) for i in self.edges[v]),self.rng.random())
            for c in sorted(b.bits(d[v]),key=penalty):
                child=d.copy();child[v]=1<<c
                ans=search(child)
                if ans is not None:return ans
                if self.timeout:break
            return None
        return search(self.var.copy())
