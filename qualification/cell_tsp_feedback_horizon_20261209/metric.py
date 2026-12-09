"""Graph generation, metric closure and fixed, source-linked paired probes."""
from collections import Counter
import heapq
import time
from task import Graph,INT,advance,apply,coins,draw,length,sha,snapshot,solve
from wide import solve_wide

class SparseGraph:
    state=Graph.state
    def __init__(self,salt,i):
        start=time.monotonic_ns();self.i=i
        self.n=n=48 if i//4%2==0 else 96
        self.family=('ring','cactus','chorded','chorded')[i%4]
        rng=coins('metric-feedback-v1',salt,i)
        def rnd(v):return next(rng)%v
        labels=list(range(n))
        for a in range(n-1,0,-1):
            j=rnd(a+1);labels[a],labels[j]=labels[j],labels[a]
        edges={};cycles=[];bridges=[]
        def add(a,b,w):
            u,v=sorted((labels[a],labels[b]))
            assert u!=v and w>0 and (u,v) not in edges
            edges[u,v]=w
            return [u,v,w]
        if self.family=='ring':
            cycles.append([add(j,(j+1)%n,8+rnd(5)) for j in range(n)])
        else:
            blocks=n//8
            for b in range(blocks):
                cycles.append([add(8*b+j,8*b+(j+1)%8,8+rnd(5 if self.family=='cactus' else 28)) for j in range(8)])
            for b in range(1,blocks):
                prior=rnd(b);bridges.append(add(8*b+rnd(8),8*prior+rnd(8),26+rnd(39)))
            if self.family=='chorded':
                for b in range(blocks):
                    k=0
                    while k<2:
                        j=rnd(8);v=(j+2+rnd(5))%8
                        a,c=8*b+j,8*b+v
                        if tuple(sorted((labels[a],labels[c]))) in edges:continue
                        add(a,c,6+rnd(31));k+=1
                k=0
                while k<(blocks+1)//2:
                    a,c=rnd(n),rnd(n)
                    if a//8==c//8 or tuple(sorted((labels[a],labels[c]))) in edges:continue
                    add(a,c,20+rnd(61));k+=1
        self.edges=[[a,b,w] for (a,b),w in sorted(edges.items())]
        self.cycles=cycles;self.bridges=bridges
        adj=[[] for _ in range(n)]
        for u,v,w in self.edges:adj[u].append((v,w));adj[v].append((u,w))
        self.tab=[]
        for s in range(n):
            d=[10**12]*n;d[s]=0;q=[(0,s)]
            while q:
                w,u=heapq.heappop(q)
                if w!=d[u]:continue
                for v,c in adj[u]:
                    if w+c<d[v]:
                        d[v]=w+c;heapq.heappush(q,(d[v],v))
            assert max(d)<10**12;self.tab.append(d)
        near=[sorted((j for j in range(n) if j!=u),key=lambda j:(self.tab[u][j],j)) for u in range(n)]
        self.d=(INT*(n*n))(*(v for row in self.tab for v in row));self.near=(INT*(n*(n-1)))(*(v for row in near for v in row))
        seen={0};self.initial=[0]
        while len(seen)<n:
            u=next(x for x in near[self.initial[-1]] if x not in seen);seen.add(u);self.initial.append(u)
        self.l0=length(self.tab,self.initial);self.digest=sha(self.edges)
        self.opt=None
        if self.family!='chorded':
            self.opt=2*sum(r[2] for r in bridges)
            for ring in cycles:
                costs=[r[2] for r in ring];s=sum(costs);self.opt+=min(s,2*(s-max(costs)))
            assert self.l0>=self.opt
            if self.family=='ring':assert self.l0==self.opt
        self.setup_ns=time.monotonic_ns()-start

def describe(s,n):
    return dict(cur=bytes(s[:n]).hex(),best=bytes(s[96:96+n]).hex(),current=s[192],value=s[193],stale=s[194])
def investigation(g,key):
    prefix_cost=[0]*6;s=g.state()
    advance(g,s,13,[*key,'epoch',0],4096,prefix_cost)
    old=describe(s,g.n);tape=draw(*key,'offer',1)
    codes=[13,apply(4,13,tape),apply(12,13,tape)]
    choices_commit=sha([g.digest,old,tape,codes])
    probes=[]
    for code in codes:
        horizons=[]
        for h in (256,1024,4096):
            work=[0]*6;b=snapshot(s)
            advance(g,b,code,[*key,'paired',1],h,work)
            raw=describe(b,g.n)
            assert length(g.tab,list(bytes.fromhex(raw['best'])))==raw['value'] and raw['value']<=s[193]
            assert length(g.tab,list(bytes.fromhex(raw['cur'])))==raw['current'] and work[0]==h
            horizons.append([h,work,raw])
        assert horizons[0][2]['value']>=horizons[1][2]['value']>=horizons[2][2]['value']
        probes.append(horizons)
    return dict(prefix=old,prefix_cost=prefix_cost,tape=tape,codes=codes,sealed_before_horizons=choices_commit,probes=probes)

def live(g,key):
    cfg=[('fixed',0,0,256),('reactive',1,3,256),('reactive',1,3,1024),
         ('editor',4,1,256),('editor',4,1,1024),('editor',12,1,256),('editor',12,1,1024)]
    output=[]
    for i,(mode,param,gate,width) in enumerate(cfg):
        solver=solve if width==256 else solve_wide
        r=solver(g,13,mode,param,gate,key);r['tour']=bytes(r['tour']).hex()
        if g.opt is not None:assert g.opt<=r['L']
        output.append(dict(arm=i,mode=mode,param=param,gate=gate,width=width,**r))
    return output
