"""Exact conditional tail envelope for the sealed clock law, no answer-dependent tables."""
from math import comb
from functools import lru_cache
from clock_bayes import _tables, _integer
from clock_conditional import DYNAMIC,histogram

def check(ok,label='proof'):
    if not ok:raise ValueError(label)
def plan(n):
    check(n in (32,96))
    return (8,8,8,8) if n==32 else (48,24,22,2)

def add(u,v):
    return tuple((x+y,z+w) for (x,z),(y,w) in zip(u,v))
def prod(state,weights):
    return tuple((a*p+b*q,c*p+d*q) for (p,q),(a,b,c,d) in zip(state,weights))

def group(n,a,b):
    seed=tuple((1,0) for _ in range(12))
    seed2=tuple((0,1) for _ in range(12))
    X=[seed]
    Y=[seed2]
    for pair in _tables(n)[a:b]:
        for obj in (X,Y):
            old=obj[:]
            obj.clear()
            for k in range(len(old)+1):
                r=prod(old[k],pair[1]) if k<len(old) else None
                s=prod(old[k-1],pair[0]) if k else None
                obj.append(s if r is None else r if s is None else add(r,s))
    return [(comb(b-a,k),tuple((p,q,r,s) for (p,r),(q,s) in zip(x,y)))
            for k,(x,y) in enumerate(zip(X,Y))]

def terminal(n,r):
    seed=tuple((1,0) for _ in range(12))
    seed2=tuple((0,1) for _ in range(12))
    ans=[]
    for word in range(1<<r):
        x,y=seed,seed2
        for j,pair in enumerate(_tables(n)[n-r:]):
            weights=pair[(word>>j&1)^1]
            x=prod(x,weights);y=prod(y,weights)
        ans.append((word.bit_count(),tuple((p,q,r,s)for (p,r),(q,s)in zip(x,y))))
    return ans

def partition(n):
    """Canonical rows have positive majority. Key is per-block negatives and terminal negative mask."""
    u,v,w,r=plan(n)
    m1=group(n,0,u)
    m2=group(n,u,u+v)
    m3=group(n,u+v,u+v+w)
    suf=terminal(n,r)
    buckets=[[] for _ in range(n//2)]
    both=((1,1),)*12
    for i,(cx,A)in enumerate(m1):
        if i>=len(buckets):break
        a=prod(both,A)
        for j,(cy,B)in enumerate(m2):
            if i+j>=len(buckets):break
            b=prod(a,B)
            for m,(cz,C) in enumerate(m3):
                if i+j+m>=len(buckets):break
                c=prod(b,C)
                for t,(k,D)in enumerate(suf):
                    if i+j+m+k>=len(buckets):continue
                    q=prod(c,D)
                    mass=sum(q[h][1] for h in DYNAMIC)
                    gain=sum(x-y for y,x in q)
                    buckets[i+j+m+k].append(((i,j,m,t),cx*cy*cz,mass,gain))
    return buckets

def bounds(items,count,normal,level):
    return sum(min(c,(count*s)//(level*normal)) for key,c,s,g in items)

def cut(items,count,normal):
    budget=count//512
    l=0;h=512
    while l+1<h:
        t=(l+h)//2
        if bounds(items,count,normal,t)<=budget:h=t
        else:l=t
    assert bounds(items,count,normal,h)<=budget
    return h


def summary(n,k,row):
    count=comb(n,k)
    normal=sum(histogram(n)[1][n-k][j] for j in DYNAMIC)
    check(count==sum(r[1] for r in row),'static normalization')
    check(normal==sum(r[2]for r in row),'minority normalization')
    t=cut(row,count,normal)
    return dict(k=k,n=count,cap=count//512,t=t,charge=bounds(row,count,normal,t),
                old512=bounds(row,count,normal,512))

def order32(key):
    i,j,z,bits=key
    return ((i*9+j)*9+z)*256+bits

@lru_cache(maxsize=2)
def blocks(n):
    u,v,w,r=plan(n)
    return group(n,0,u),group(n,u,u+v),group(n,u+v,u+v+w),terminal(n,r)

def bulk(n,key):
    i,j,z,bits=key
    a,b,c,s=blocks(n)
    vec=((1,1),)*12
    for mat in (a[i],b[j],c[z],s[bits]):vec=prod(vec,mat[1])
    return a[i][0]*b[j][0]*c[z][0],sum(vec[h][1] for h in DYNAMIC)

from pathlib import Path
import json,hashlib
from clock_bayes import Circuit

@lru_cache(maxsize=1)
def rules():
    data=Path(__file__).with_name('cc_rules.json').read_bytes()
    tab=json.loads(data)
    return hashlib.sha256(data).hexdigest(),frozenset(tab['code32']),tab['t96']

class Gate:
    """Companion to the preexisting guard. No unbounded trace, no labels."""
    def __init__(self,n):
        self.n=n
        self.circuit=Circuit(n)
        self.cuts=plan(n)
        self.counts=[0,0,0,0]
        self.identity=rules()[0]

    def feed(self,x):
        self.circuit.feed(x)
        t=self.circuit.t-1
        if x==-1:
            u,v,w,_=self.cuts
            if t<u:self.counts[0]+=1
            elif t<u+v:self.counts[1]+=1
            elif t<u+v+w:self.counts[2]+=1
            else:self.counts[3]|=1<<(t-u-v-w)

    def snapshot(self):
        c=self.circuit
        return json.dumps([self.identity,self.n,c.t,self.counts,c.positive,c.negative],separators=(',',':'))

    @classmethod
    def resume(cls,raw):
        ident,n,t,counts,p,r=json.loads(raw)
        gate=cls(n);u,v,w,m=gate.cuts
        check(ident==gate.identity and type(t)is int and 0<=t<=n,'version or time')
        lim=(min(u,t),max(0,min(v,t-u)),max(0,min(w,t-u-v)),(1<<max(0,t-u-v-w))-1)
        check(len(counts)==4 and all(type(x)is int and 0<=x<=y for x,y in zip(counts,lim)),'counts')
        check(len(p)==len(r)==12 and all(type(x)is int and 0<x<=2*640**t for x in p+r),'masses')
        gate.circuit.t=t;gate.counts=counts
        gate.circuit.positive=p;gate.circuit.negative=r
        return gate

    def detail(self,base,fee):
        check(base in (-1,1)and fee in (8,16) and self.circuit.t==self.n,'terminal contract')
        n=self.n;u,v,w,m=self.cuts
        p=self.circuit.positive;r=self.circuit.negative
        i,j,z,bits=self.counts
        if base==-1:
            p,r=r,p;i,j,z,bits=u-i,v-j,w-z,((1<<m)-1)^bits
        k=i+j+z+bits.bit_count()
        if 2*k>=n or 64*(sum(r)-sum(p))<=fee*sum(p):
            return False,False,False
        mass=sum(r[jj]for jj in DYNAMIC)
        count=comb(n,k)
        normal=sum(histogram(n)[1][n-k][jj]for jj in DYNAMIC)
        prior=count*mass>=512*normal
        key=i,j,z,bits
        if n==32:
            return order32(key)in rules()[1],prior,False
        threshold=rules()[2][k]
        fine=count*mass>=threshold*normal
        size,s=bulk(n,key)
        return bool(fine or count*s>=threshold*normal*size),prior,fine
    def finish(self,base,fee):
        return -base if self.detail(base,fee)[0] else base
