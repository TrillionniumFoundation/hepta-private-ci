"""Rigorous fixed-clock bounds for affine projections of positive low-pass modes.
Inputs are the binary64 features/drive of the pinned front end as exact dyadics.
No access to any task questions or labels.
"""
import numpy as np
from functools import lru_cache
from fractions import Fraction as F
from lease_setup import need,sha
from lease_theta import S,ceil,exact,exp_floor

A=2**180
def binary(v):
    x,y=float(v).as_integer_ratio()
    need(A%y==0,'increase dyadic scale')
    return (A//y)*x

def synthetic(model,native,ref,guard):
    cur=[(model.initial(),(),0)]
    samples=[];xs=[];tt=[];start=native.calls
    for d in range(1,9):
        nxt=[]
        for state,trace,old in cur:
            for bit in [0,1]:
                x=np.zeros(32);x[1]=2*bit-1
                yy,s,vv=model.step(x,state,elapsed=1.,native=native)
                guard.observe(model,state,1.,yy,s,vv)
                x[1]=0
                yy,q,v=model.step(x,s,elapsed=1.,native=native)
                guard.observe(model,s,1.,yy,q,v)
                need(q.receipt==0 and q.receipt_cursor==-1 and max(abs(v))<=1,'feature envelope')
                U=trace+tuple(tuple(map(binary,h.boundary[-1,:4])) for h in (s,q))
                need(all(0<=r<=A for u in U for r in u),'drive')
                y=2*bit-1,2*old-1
                samples.append((tuple(map(binary,v[:64])),U,y))
                xs.append(v);tt.append(y);nxt.append((q,U,bit))
        cur=nxt
    need(sha(np.array(xs,dtype='<f8').tobytes())==ref['features'] and
         sha(np.array(tt,dtype='<i2').tobytes())==ref['spec'],'front end or specification changed')
    need(native.calls-start==510*2*376,'full native coverage')
    return samples

def radius(r):
    # Includes real decimal nominal and actual rounded Python endpoints.
    unit=F(str(r))
    return max(S*unit.numerator//unit.denominator,exact(float(r)),S-exact(1.-float(r)),exact(1.+float(r))-S)

def kernels(m):
    table=list(zip(map(exact,m.rates),map(exact,m.memory_weights)))
    need(len(table)==15 and min(a for a,b in table)>0 and max(a for a,b in table)<7000*S and
        min(b for a,b in table)>0 and sum(b for a,b in table)<=S,'weights')
    @lru_cache(None)
    def evaluate(t):
        need(t>0,'time')
        kl=ku=pl=pu=0
        for a,b in table:
            x,y=exp_floor(-a*t)
            kl+=x*b;ku+=y*b
            pl+=x*a*b;pu+=y*a*b
        # K, K', both intervals scaled by 10^80
        return kl//S,ceil(ku,S),-ceil(pu,S*S),-pl//(S*S)
    return evaluate,sum(b for a,b in table)

class Score:
    def __init__(self,k,mass,w,j):
        self.w=tuple(map(binary,w))
        need(not any(self.w[68:70]) and len(w)==71 and
             all(float(np.float32(z))==z for z in w),'F32')
        self.theta=self.w[64:68]
        self.nz=[(i,v)for i,v in enumerate(self.w[:64]) if v]
        self.n=sum(map(abs,self.w[:-1]))
        self.norm=self.n*A*S
        self.q=sum(map(abs,self.theta))
        need(0<self.n and self.n+abs(self.w[-1])<=A*102//100,'score magnitude')
        self.k=k;self.j=j;self.mass=mass
        # numerator scaled by A^2*S
        self.error=(7*self.q*A*(S//10**11)+2*A*A*(S//10**14))
    def decompose(self,row):
        h,trace,target=row
        sign=target[self.j]
        constant=A*self.w[-1]+sum(h[i]*v for i,v in self.nz)
        constant-=sum(self.theta)*A
        prev=A*sum(self.theta)
        D=[]
        for u in trace:
            val=2*sum(v*x for v,x in zip(self.theta,u))
            D.append(sign*(prev-val))
            prev=val
        return sign*(constant*S+prev*self.mass),D
    def tangent(self,C,D,R):
        # First order at 1. Exact enclosure of the real Taylor lower expression.
        n=len(D)
        lower=C;upper=C
        sl=su=0
        for i,v in enumerate(D):
            h=n-i
            kl,ku,dl,du=self.k(h*S)
            upper+=max(v*kl,v*ku)
            lower+=min(v*kl,v*ku)
            sl+=min(v*dl,v*du);su+=max(v*dl,v*du)
            lower-=ceil(R*max(abs(sl),abs(su)),S)
            if v<0:
                left=self.k(h*(S-R))[1]
                rem=max(0,left-kl+ceil(R*h*du,S))
                lower+=v*rem
        return lower,upper
    def value(self,C,D,spans):
        lower=upper=C;lag=0
        for v,t in zip(reversed(D),reversed(spans)):
            lag+=t
            a,b,_,_=self.k(lag)
            lower+=min(v*a,v*b);upper+=max(v*a,v*b)
        return lower,upper
    def isolate(self,C,D,R,box=None):
        # Eliminate all coordinates with strictly signed derivative intervals.
        lo=[S-R]*len(D);hi=[S+R]*len(D)
        if box is not None:lo,hi=map(list,box)
        rounds=0
        while True:
            rounds+=1
            low=high=0;ll=sum(lo);hh=sum(hi)
            gradients=[];mods=0
            for i,v in enumerate(D):
                _,_,a,_=self.k(ll);_,_,_,b=self.k(hh)
                ll-=lo[i];hh-=hi[i]
                low+=min(v*a,v*b)
                high+=max(v*a,v*b)
                gradients.append((low,high))
                if lo[i]!=hi[i]:
                    if low>=0:hi[i]=lo[i];mods+=1
                    elif high<=0:lo[i]=hi[i];mods+=1
            if not mods:break
        at=[];reserve=0;free=0;cost=[]
        for a,b,(l,h) in zip(lo,hi,gradients):
            at.append(a if l+h>=0 else b)
            cost.append(min(-l,h)*(b-a))
            if a!=b:
                free+=1
                reserve+=ceil(min(-l,h)*(b-a),S)
        lb,ub=self.value(C,D,at)
        ix=cost.index(max(cost))
        return lb-reserve,ub,at,free,rounds,(lo,hi,ix)
    def assess(self,samples,r,*,tight=False,exact_r=None):
        R=radius(r) if exact_r is None else exact_r
        queue=[]
        corner_lo=None;corner_hi=None;corner_at=None;corners=0
        minimum=None;upper=None;old=None;hist={};best=None;at=None
        max_rounds=0
        neg=undecided=0
        for i,row in enumerate(samples):
            C,D=self.decompose(row)
            l,g=self.tangent(C,D,R)
            e,u,vertex,free,rounds,box=self.isolate(C,D,R)
            max_rounds=max(max_rounds,rounds)
            hist[free]=hist.get(free,0)+1
            e=max(e,l)
            need(e<=u,'wrong orientation')
            if old is None or l<old:old=l
            if minimum is None or e<minimum:minimum=e;best=i
            if upper is None or u<upper:upper=u;at=[i,[str(F(v,S)) for v in vertex]]
            if tight:
                from itertools import product
                queue.append((e,i,C,D,box))
                # A signed derivative also rules out the dominated binary endpoint.
                need(free<=8,'corner budget')
                ends=[(a,b) if a!=b else (a,) for a,b in zip(box[0],box[1])]
                for v in product(*ends):
                    l0,h0=self.value(C,D,v)
                    if corner_lo is None or l0<corner_lo:corner_lo=l0
                    if corner_hi is None or h0<corner_hi:
                        corner_at=[i,[int(x>S) for x in v]]
                        corner_hi=h0
                    corners+=1
            if u+self.error<=0:neg+=1
            elif e-self.error<=0:undecided+=1
        # Optional interval branch-and-bound for final small gaps. Drop a box
        # only if its lower bound already certifies the requested resolution.
        split=0
        if tight:
            import heapq
            tol=self.norm//10**16
            heapq.heapify(queue)
            while upper-queue[0][0]>tol:
                lb,i,C,D,(lo,hi,ix)=heapq.heappop(queue)
                mid=(lo[ix]+hi[ix])//2
                need(lo[ix]<mid<hi[ix] and split<5000,'subdivision budget')
                split+=1
                for left in (True,False):
                    aa,bb=lo.copy(),hi.copy()
                    if left:bb[ix]=mid
                    else:aa[ix]=mid
                    e,u,vertex,_,_,box=self.isolate(C,D,R,(aa,bb))
                    if u<upper:upper=u;at=[i,[str(F(v,S)) for v in vertex]]
                    need(max(e,lb)<=u,'child')
                    heapq.heappush(queue,(max(e,lb),i,C,D,box))
            minimum,best=queue[0][:2]
        def down(v):return float(np.nextafter(float(F(v,self.norm)),-np.inf))
        def up(v):return float(np.nextafter(float(F(v,self.norm)),np.inf))
        endpoints=None
        if tight:
            endpoints=dict(real_min=[down(corner_lo),up(corner_hi)],schedule=corner_at,
                          retained_vertices=corners,total_vertices=sum(2**(3*k) for k in range(1,9)),
                          interior_gain_lower=down(corner_lo-upper-2*self.error))
        return dict(refinements=split,endpoint_only=endpoints,real_min=[down(minimum),up(upper)],numerical_reserve=up(self.error),
            robust=down(minimum-self.error),taylor=down(old-self.error),schedule=at,lower_case=best,
            remaining={str(k):v for k,v in hist.items()},max_rounds=max_rounds,negative_vertex=neg,
            undecided=undecided)
