"""Clocked read of additive context counts. Focused gate has two extra scalar states."""
from pathlib import Path
from collections import Counter,defaultdict
import ctypes as C
import numpy as np
import math
from ..analytic_q42_20261229.evaluate import build
from ..byte_memory_20261229.read import static,need
from ..byte_retention_20261229.field import nearest,fingerprint

Q=1<<27
INIT=5/16
PRIOR=5*Q//16
THR=3*Q//8
KEYS=('static','count','field_count','support','doubled','instant','average','fast','fixed','scene','native')
CORE=KEYS[:8]
MAIN=KEYS.index('scene')


def support(k,n):
    need(type(k) is int and type(n) is int and 2<=k<=6 and n>=0,'support')
    h=1<<(6-k)
    a=(128+n)/((128+2*n)*h)
    d=.5+2.5*h/(h+n)
    w=nearest(Q*(128+n)*(6*h+n),2*(128+2*n)*h*(h+n))
    return a,d,w


def gate(f,s):
    return (.375+2*f)*(1+4*max(0.,s-.375)*(1-f))


class Model:
    def __init__(self,tab,work):
        self.table=tab
        self.lib,self.receipt=build(Path(__file__).with_name('scene.hepta'),work/'scene.so')
        for f,n in [(self.lib.scene_step,2),(self.lib.scene_gate,1),(self.lib.scene_mass,5)]:
            f.argtypes=(C.c_uint64,)*n
            f.restype=C.c_uint64
        keys=sorted(k for k in tab if len(k)>=2)
        coeff=([support(k,0) for k in range(2,7)]+[support(len(k),tab[k][1]) for k in keys])
        b=np.asarray([w for _,_,w in coeff],dtype='<u4').tobytes()
        pin=work/'gain.bin'
        with pin.open('xb') as w:w.write(b)
        saved=pin.read_bytes()
        need(saved==b,'materialization')
        numbers=np.frombuffer(saved,dtype='<u4').tolist()
        rows=[(a,d,w) for (a,d,_),w in zip(coeff,numbers,strict=True)]
        self.info=dict(sha256=fingerprint(saved),bytes=len(saved),count=len(rows),
                       keys=fingerprint(b''.join(bytes([len(k)])+k for k in keys)))
        self.defaults=rows[:5]
        self.fields=dict(zip(keys,rows[5:],strict=True))
        self.stats=dict(consumed=0,issued=0,coincidences=0,counts=0,charged=0,fast_rate=0,
                        switch_changes=0,peak=0,peak_gate=0.,max_delta=0.,sum_delta=0.)

    def step(self,s,p):
        f,z=divmod(s,2*Q)
        need(0<=p<=Q and 0<=f<=Q and z<=Q,'clock domain')
        val=self.lib.scene_step(s,p)
        e=nearest(Q*Q,Q+32*p)
        jump=int(abs(e-z)>=Q//2)
        d=16 if jump else 32
        a=nearest(f+3*e,4)
        b=nearest((d-1)*z+e,d)
        need(val==2*(2*Q*a+b)+jump,'native clock')
        return divmod(val,2)

    def activation(self,s):
        f,z=divmod(s,2*Q)
        need(0<=f<=Q and z<=Q,'gate domain')
        val=self.lib.scene_gate(s)
        b=Q+nearest(4*max(0,z-THR)*(Q-f),Q)
        need(val==nearest(b*(2*f+THR),Q),'native gate')
        return val

    def mass(self,n,a,g,s,h):
        need(0<n<=385 and 0<a<=3*Q and 0<g<=9*Q and 0<=s<=Q and 0<=h<=Q,'readout domain')
        val=self.lib.scene_mass(n,a,g,s,h)
        w=nearest(a*g,Q)
        need(val==n*nearest(w*(Q+8*s),Q+8*h),'native charge')
        return val


class Cell:
    def __init__(self,model):
        self.model=model
        self.ctx=b''
        self.pos=0
        self.f=self.s=INIT
        self.fixed=INIT
        self.packed=2*Q*PRIOR+PRIOR
        self.surprise=self.acc=0.
        self.rows=defaultdict(Counter)
        self.size=0

    def consume(self,x):
        need(type(x) is int and 0<=x<256 and self.pos<385,'input')
        m=self.model
        r=m.stats
        p=static(m.table,self.ctx,x)
        e=1/(1+32*p)
        fast=abs(self.s-e)>=.5
        self.f=(self.f+3*e)/4
        self.s+=(e-self.s)/(16 if fast else 32)
        self.fixed+=(e-self.fixed)/32
        self.packed,flag=m.step(self.packed,round(Q*p))
        r['fast_rate']+=int(fast)
        r['switch_changes']+=int(fast!=flag)
        r['consumed']+=1
        self.surprise=e
        self.acc+=e
        for k in range(2,len(self.ctx)+1):
            row=self.rows[self.ctx[-k:]]
            if x not in row:self.size+=1
            row[x]+=1
            r['counts']+=1
        r['peak']=max(r['peak'],self.size)
        self.ctx=(self.ctx+bytes([x]))[-6:]
        self.pos+=1

    def issue(self):
        m=self.model
        ctx=self.ctx
        need(self.pos>0,'no bytes')
        g=gate(self.f,self.s)
        fixed=gate(self.f,self.fixed)
        qg=m.activation(self.packed)
        m.stats['peak_gate']=max(m.stats['peak_gate'],g)
        m.stats['issued']+=1
        w={}
        totals=[1.]*(len(KEYS)-1)
        for k in range(len(ctx),1,-1):
            key=ctx[-k:]
            row=self.rows.get(key)
            if not row:continue
            m.stats['coincidences']+=1
            a,d,aq=m.fields.get(key,m.defaults[k-2])
            for v,count in row.items():
                p=static(m.table,ctx,v)
                u=p if key==ctx else static(m.table,key,v)
                z=(a*count)*((1+8*u)/(1+8*p))
                value=z*d
                q=m.mass(count,aq,qg,round(Q*u),round(Q*p))
                m.stats['charged']+=1
                cols=(count/(1<<(6-k)),z,value,2*value,
                      value*(.375+2*self.surprise),value*(.375+2*self.acc/self.pos),
                      value*(.375+2*self.f),value*fixed,value*g,q/Q)
                w[v]=cols
                for i,b in enumerate(cols):totals[i]+=b
            break
        return ctx,w,tuple(totals)

    def score(self,record,y):
        ctx,mass,t=record
        z=mass.get(y,(0.,)*len(t))
        p=static(self.model.table,ctx,y)
        probs=(p,)+tuple((p+a)/d for a,d in zip(z,t,strict=True))
        need(len(probs)==len(KEYS) and min(probs)>0 and max(probs)<=1,'probability')
        losses=[-math.log(x) for x in probs]
        delta=abs(losses[MAIN]-losses[-1])
        r=self.model.stats
        r['max_delta']=max(r['max_delta'],delta)
        r['sum_delta']+=delta
        return losses


def stream(model,body,prefix=b''):
    need(2<=len(body) and len(body)+len(prefix)<=385,'stream')
    c=Cell(model)
    for x in prefix:c.consume(x)
    terms=[]
    for i in range(len(body)-1):
        c.consume(body[i])
        decision=c.issue()
        terms.append(c.score(decision,body[i+1]))
    return np.asarray(terms,dtype=np.float64)
