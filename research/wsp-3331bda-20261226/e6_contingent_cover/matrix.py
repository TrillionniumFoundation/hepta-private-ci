"""Retimed-tree programs, exact min threshold gains and adverse path witnesses."""
from pool import F,np,Game,retime,WIDE,check,direct_bound,singleton
from mix import Union
from contingent import Kernel,integer
from joint import M
from math import lcm

class Constraints:
    def __init__(self,p,old,batch):
        self.p=p
        self.old=old
        self.batch=batch
        self.g=g=Game(p,retime(p,old))
        self.flow=flow=Union(p,batch)
        assert self.allowed()
        self.trees=list(flow.pure())
        assert len(self.trees)==len(set(self.trees))==flow.size()
        self.idx={t:j for j,t in enumerate(self.trees)}
        assert all(t in self.idx for w,t in batch)
        self.unit=100*lcm(*(r.fee.denominator for r in tuple(flow.table)+old))
        self.knots=sorted({int(self.unit*(r.fee+s)) for r in tuple(flow.table)+old for s in (-1,1)})
        g.T=len(self.knots)
        self.proc=Kernel(g,WIDE)
        self.d=self.proc.d*self.unit
        self.cache={}
        self.origin=np.stack([self.z(r) for r in old],axis=2)
        self.targets=[]
        for t in self.trees:
            check(p,t)
            stop={r.path:r for r in t}
            chosen=[]
            for x in g.base:
                a,=[stop[x.path[:k]] for k in range(len(x.path)+1) if x.path[:k] in stop]
                assert a.fee<=x.fee and a.n<=x.n
                chosen.append(a)
            self.targets.append(tuple(chosen))
        self.A=np.stack([np.stack([self.z(r) for r in u],axis=2)-self.origin
                         for u in self.targets],axis=3)
        self.n=len(self.trees)

    def allowed(self,cap=256):
        return self.flow.size()<=cap and all(r.path in self.g.fees for r in self.flow.table)

    def z(self,r):
        if r in self.cache:
            return self.cache[r]
        assert r.q in (0,1)
        a=[]
        for y in (0,1):
            gain=(1 if r.q==y else -1)*self.unit-int(r.fee*self.unit)
            a.append([gain-r.n*(self.unit//100)-5*max(-gain-k,0) for k in self.knots])
        self.cache[r]=np.asarray(a,dtype=object)
        return self.cache[r]

    def separate(self,values):
        score,bits=self.proc.worst(values)
        w,k=map(int,np.unravel_index(score.argmin(),score.shape))
        return int(score[w,k]),(w,k,int(bits[w,k]))

    def inequality(self,key):
        w,k,f=key
        probs=integer(self.proc.masses(w,f))
        return probs@self.A[self.g.signs[w],k]

    def pack(self,weights):
        assert sum(weights)==M and min(weights)>=0
        return tuple((F(int(v),M),t) for v,t in zip(weights,self.trees,strict=True) if v)

    def costs(self,weights):
        y=np.zeros_like(self.origin)
        for j,x in enumerate(weights):
            if x:
                y+=int(x)*self.A[:,:,:,j]
        return y

    def assess(self,weights):
        val,key=self.separate(self.costs(weights))
        assert val==self.inequality(key)@integer(weights)
        return F(val,self.d*M),key

    def direct(self,weights):
        q=self.pack(weights)
        actual=direct_bound(Game(self.p,self.g.base),self.old,q,WIDE)
        assert self.assess(weights)[0]==actual
        return actual

    def adversary(self,i,key):
        w,k,bits=key
        u=self.g.signs[w]
        probs=integer(self.proc.masses(w,bits))
        a=self.origin[u]
        b=self.A[u,:,:,i]+a
        offset=np.asarray(self.knots,dtype=object)*self.proc.d
        return F(max(4*(b@probs)-offset)-max(4*(a@probs)-offset),4*self.d)

    def analyze(self):
        vals=[]
        witnesses=[]
        events=[]
        for j,t in enumerate(self.trees):
            v,k=self.separate(self.A[:,:,:,j])
            vals.append(F(v,self.d))
            events.append(k)
            witnesses.append(self.adversary(j,k))
        assert all(a<=b for a,b in zip(vals,witnesses,strict=True))
        return vals,witnesses,events
