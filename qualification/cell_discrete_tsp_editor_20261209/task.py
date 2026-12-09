"""Integer Euclidean graphs, starting tour, common real 2-opt and editor kernels."""
import ctypes as C
import hashlib
import json
import math
from pathlib import Path
import time

from native_edit import edit

ROOT=Path(__file__).resolve().parent
INT=C.c_int
LIB=C.CDLL(str(ROOT/'inner.so'))
LIB.advance.argtypes=[INT,C.POINTER(INT),C.POINTER(INT),C.POINTER(INT),INT,C.c_uint64,INT,C.POINTER(INT)]
LIB.advance.restype=None
FAMILIES=('uniform','two','multi','jitter')
MASK=(1<<64)-1
def plain(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(obj):return hashlib.sha256(plain(obj)).hexdigest()
def seed(*parts):return int.from_bytes(hashlib.sha256(plain(parts)).digest()[:8],'big')
def coins(*parts):
    s=seed(*parts)
    while True:
        s=(s+0x9e3779b97f4a7c15)&MASK;z=s
        z=((z^(z>>30))*0xbf58476d1ce4e5b9)&MASK
        z=((z^(z>>27))*0x94d049bb133111eb)&MASK
        yield z^(z>>31)
def draw(*parts):
    g=coins(*parts)
    return (next(g)%10,next(g)%10,next(g)%2)
def apply(e,q,t):
    a,b=edit(divmod(e,5),divmod(q,5),t)
    return 5*a+b
def distance(a,b):
    sq=sum((i-j)**2 for i,j in zip(a,b));r=math.isqrt(sq)
    return r+int(4*sq>=(2*r+1)**2)
def coordinates(salt,phase,i):
    if phase=='dev':family=FAMILIES[i%2];n=48 if i//2%2==0 else 96
    else:family=FAMILIES[i%4];n=48 if i//4%2==0 else 96
    g=coins('tsp-v1',salt,phase,i);mod=lambda n:next(g)%n
    centers=[(1500+mod(7000),1500+mod(7000)) for _ in range(5)]
    pts=[];seen=set();side=math.isqrt(n-1)+1
    while len(pts)<n:
        if family=='uniform':p=mod(10000),mod(10000)
        elif family=='jitter':
            a,b=divmod(len(pts),side);p=(a*1000+mod(301),b*1000+mod(301))
        else:
            k=mod(2 if family=='two' else 5)
            c=[(2200,2500),(7400,7100)][k] if family=='two' else centers[k]
            r=700 if family=='two' else (150,350,650,950,1200)[k]
            p=(c[0]+mod(2*r+1)-r,c[1]+mod(2*r+1)-r)
        if p not in seen:pts.append(p);seen.add(p)
    return family,pts
def length(tab,tour):return sum(tab[u][tour[(i+1)%len(tour)]] for i,u in enumerate(tour))
class Graph:
    def __init__(self,salt,phase,i):
        begin=time.perf_counter_ns();self.family,self.pts=coordinates(salt,phase,i);self.n=n=len(self.pts)
        self.tab=[[distance(a,b) for b in self.pts] for a in self.pts]
        near=[sorted((j for j in range(n) if j!=i),key=lambda j:(self.tab[i][j],j)) for i in range(n)]
        self.d=(INT*(n*n))(*(v for row in self.tab for v in row))
        self.near=(INT*(n*(n-1)))(*(v for row in near for v in row))
        unseen=set(range(1,n));t=[0]
        while unseen:
            v=next(j for j in near[t[-1]] if j in unseen);t.append(v);unseen.remove(v)
        self.initial=t;self.l0=length(self.tab,t);self.digest=sha(self.pts)
        self.setup_ns=time.perf_counter_ns()-begin
    def state(self):
        s=(INT*195)()
        for i,v in enumerate(self.initial):s[i]=s[96+i]=v
        s[192]=s[193]=self.l0;return s
def snapshot(s):return (INT*195).from_buffer_copy(s)
def advance(g,s,q,key,num,cost):
    c=(INT*6)();LIB.advance(g.n,g.d,g.near,s,q,seed(*key),num,c)
    for k in range(6):cost[k]+=c[k]
    assert c[0]==num
    return s
def reactive(q,rule,improved,epoch):
    i,j=divmod(q,5)
    if rule==0:return (4 if not improved else 1)*5+(0 if not improved else 3)
    if rule==1:return (0 if not improved else 4)*5+(1 if not improved else 4)
    if rule==2:return 5*(4-i)+(4-j)
    return (0,24,12)[epoch-1]
def solve(g,q0,mode,param,gate,runkey):
    started=time.perf_counter_ns();s=g.state();q=q0;cost=[0]*6
    events=[];last=True
    for epoch in range(4):
        start=s[193];remaining=4096
        go=epoch>0 and mode!='fixed' and (gate==1 or (gate==2 and not last) or (gate==3 and last))
        if go:
            old=q
            y=apply(param,q,draw(*runkey,'offer',epoch)) if mode=='editor' else reactive(q,param,last,epoch)
            c1,c2=snapshot(s),snapshot(s)
            key=[*runkey,'paired',epoch]
            advance(g,c1,q,key,256,cost);advance(g,c2,y,key,256,cost)
            take=c2[193]<c1[193]
            s=c2 if take else c1;q=y if take else q
            events.append([epoch,old,y,int(take),c1[193],c2[193]])
            remaining-=512
        advance(g,s,q,[*runkey,'epoch',epoch],remaining,cost)
        last=s[193]<start
    tour=list(s[96:96+g.n])
    assert sorted(tour)==list(range(g.n)) and length(g.tab,tour)==s[193]<=g.l0 and cost[0]==16384
    return dict(L=s[193],tour=tour,cost=cost,events=events,elapsed_ns=time.perf_counter_ns()-started)
