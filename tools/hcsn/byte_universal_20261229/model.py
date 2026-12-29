"""Causal byte model with no loaded corpus counts or language identifier."""
import ctypes as C
import math,struct
from pathlib import Path
from collections import Counter
import numpy as np
from ..analytic_q42_20261229.evaluate import build
from ..byte_retention_20261229.field import fingerprint,nearest,need

ARMS=('uniform','wb','wb_mask','quarter','half','maturity','twice','instant','fast','mean','pair','native')
TREAT=ARMS.index('pair')
Q=1<<27
EPS=1/1024


def maturity(t):
    need(type(t) is int and 1<=t<=384,'time')
    m=t*Q*Q
    h=math.isqrt(m//1536)
    return h+int(4*m>=(2*h+1)**2*1536)


def role(context):
    for i,x in enumerate(reversed(context)):
        if 128<=x<192:continue
        need_bytes=1 if 194<=x<224 else 2 if 224<=x<240 else 3 if 240<=x<=244 else 0
        return int(i<need_bytes)
    return -1


class Model:
    def __init__(self,work):
        self.lib,self.receipt=build(Path(__file__).with_name('pulse.hepta'),work/'pulse.so')
        for fn,arity in [(self.lib.pulse,2),(self.lib.strength,2),(self.lib.combine,4)]:
            fn.argtypes=(C.c_uint64,)*arity
            fn.restype=C.c_uint64
        raw=struct.pack('<384I',*[maturity(t) for t in range(1,385)])
        path=work/'rates.bin'
        with path.open('xb') as f:f.write(raw)
        b=path.read_bytes()
        need(raw==b,'materialization')
        self.weights=struct.unpack('<384I',b)
        self.info=dict(coefficients=len(self.weights),sha256=fingerprint(b),bytes=len(b))
        self.stats=dict(spikes=0,reads=0,emits=0,counts=0,skips=0,peak=0,
                        mask_unknown=0,mask_misses=0,max_delta=0.,sum_delta=0.)

    def step(self,state,hits):
        f,s=divmod(state,2*Q)
        need(0<=f<=Q and s<=Q and type(hits) is int and 0<=hits<=6,'clock')
        y=self.lib.pulse(state,hits)
        z=nearest(Q*hits,6)
        need(divmod(y,2*Q)==(nearest(f+z,2),nearest(31*s+z,32)),'pulse')
        self.stats['spikes']+=1
        return y

    def rate(self,state,t):
        f,s=divmod(state,2*Q)
        need(0<=f<=Q and s<=Q and 1<=t<=384,'read')
        u=self.weights[t-1]
        v=self.lib.strength(state,u)
        need(v==nearest(u*(4*Q+3*(f-s)),4*Q),'strength')
        self.stats['reads']+=1
        return v

    def mix(self,parent,n,d,r):
        need((parent==0 or n<=parent<=384) and 1<=n<=384 and
              1<=d<=min(n,256) and 0<=r<=7*Q//8,'mix domain')
        v=self.lib.combine(parent,n,d,r)
        a=3*Q//4 if not parent else nearest((parent-n)*r,parent)
        need(v==nearest(n*a*Q,n*a+d*Q) and v<Q,'mix')
        self.stats['emits']+=1
        return v/Q


class Cell:
    def __init__(self,model):
        self.m=model
        self.tab={}
        self.ctx=b''
        self.t=self.size=self.state=self.total=0
        self.f=self.s=self.z=0.

    def consume(self,x):
        need(type(x) is int and 0<=x<256 and self.t<384,'stream')
        row=self.tab
        h=self.ctx
        hits=0
        for k in range(len(h)+1):
            key=h[-k:] if k else b''
            if key not in row:row[key]=[Counter(),0,0]
            a=row[key]
            if x not in a[0]: self.size+=1
            elif k: hits+=1
            a[0][x]+=1
            a[1]+=1
            a[2]+=int(128<=x<192)
        self.total+=hits
        self.z=hits/6
        self.f=(self.f+self.z)/2
        self.s=(31*self.s+self.z)/32
        self.state=self.m.step(self.state,hits)
        self.m.stats['counts']+=len(h)+1
        self.m.stats['peak']=max(self.m.stats['peak'],self.size)
        self.t+=1
        self.ctx=(h+bytes([x]))[-6:]

    def issue(self):
        # The immutable history of counts and all interpolations are saved before scoring.
        need(self.t>0,'no context')
        t=self.t
        u=math.sqrt(t/1536)
        rates=(.25,.5,u,2*u,u*(1+.75*(self.z-.25)),u*(1+.75*(self.f-.25)),
               u*(1+.75*(self.f-self.total/(6*t))),u*(1+.75*(self.f-self.s)))
        r=self.m.rate(self.state,t)
        rows=[]
        cont=[.25]*(len(ARMS)-2)
        parent=0
        for k in range(len(self.ctx)+1):
            key=self.ctx[-k:] if k else b''
            if key not in self.tab:break
            count,n,nb=self.tab[key]
            d=len(count)
            if not k:
                w=.75*n/(.75*n+d)
                alpha=(w,)*len(rates)
            else:
                need(n<=parent,'subcontext')
                m=n*(1-n/parent)
                alpha=tuple(m*v/(m*v+d) for v in rates)
                self.m.stats['skips']+=int(n==parent)
            lam=(n/(n+d),*alpha,self.m.mix(parent,n,d,r))
            parent=n
            rows.append((dict(count),n,lam))
            target=nb/n
            for j,w in enumerate(lam):
                cont[j]+=w*(target-cont[j])
        tag=role(self.ctx)
        self.m.stats['mask_unknown']+=int(tag<0)
        if tag==0:cont=[1-x for x in cont]
        norms=tuple(x+EPS*(1-x) if tag>=0 else 1. for x in cont)
        return tag,tuple(rows),norms

    def score(self,issued,y):
        tag,rows,norms=issued
        v=[1/256]*(len(ARMS)-2)
        for count,n,lam in rows:
            observed=count.get(y,0)/n
            for j,w in enumerate(lam):
                v[j]+=w*(observed-v[j])
        miss=tag>=0 and tag!=int(128<=y<192)
        penalty=EPS if miss else 1.
        p=[1/256,v[0]]+[x*penalty/a for x,a in zip(v,norms,strict=True)]
        need(len(p)==len(ARMS) and min(p)>0 and max(p)<=1+2e-13,'probability')
        losses=[-math.log(min(x,1.)) for x in p]
        err=abs(losses[TREAT]-losses[-1])
        r=self.m.stats
        r['mask_misses']+=int(miss)
        r['max_delta']=max(err,r['max_delta'])
        r['sum_delta']+=err
        return losses


def stream(model,body,prefix=b''):
    need(2<=len(body) and len(body)+len(prefix)<=385,'stream extent')
    c=Cell(model)
    for x in prefix:c.consume(x)
    out=[]
    for i in range(len(body)-1):
        c.consume(body[i])
        issued=c.issue()
        out.append(c.score(issued,body[i+1]))
    return np.asarray(out,dtype=np.float64)
