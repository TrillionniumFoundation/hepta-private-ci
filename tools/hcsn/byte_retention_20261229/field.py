"""Sparse additive transition weights, issued before the target. CPU only."""
from collections import defaultdict
import ctypes as C
from hashlib import sha256
from pathlib import Path
import math
import numpy as np
from ..byte_memory_20261229.read import Reader, static, need
from ..byte_panel_20261229.panel import Core, Q
from ..analytic_q42_20261229.evaluate import build

ARMS=('static','event','single','count','field','field_single','field_count','native')
TREAT=ARMS.index('field')
PRIMARY=ARMS[:4]+ARMS[5:7]


def nearest(n,d):
    v,r=divmod(n,d)
    return v+int(2*r>=d)


def coefficient(k,n):
    need(type(k) is int and 2<=k<=6 and type(n) is int and 0<=n,'support')
    den=(128+2*n)<<(6-k)
    return ((128+n)/den,nearest((128+n)*Q,den))


def fingerprint(x):
    return sha256(x).hexdigest()


class Field:
    def __init__(self,table,work):
        self.tab=table
        self.h=Core(work,work/'events.bin')
        self.lib,self.receipt=build(Path(__file__).with_name('charge.hepta'),work/'field.so')
        self.fn=self.lib.charge
        self.fn.argtypes=(C.c_uint64,)*4
        self.fn.restype=C.c_uint64
        # A single row per reference context and five default values in length order.
        keys=sorted(ctx for ctx in table if len(ctx)>=2)
        values=([coefficient(k,0) for k in range(2,7)] +
                [coefficient(len(ctx),table[ctx][1]) for ctx in keys])
        src=np.array([q for _,q in values],dtype='<u4').tobytes()
        dest=work/'gain.bin'
        with dest.open('xb') as w:w.write(src)
        wire=dest.read_bytes()
        need(src==wire,'coefficient round trip')
        self.gain_sha=fingerprint(wire)
        self.key_sha=fingerprint(b''.join(bytes([len(ctx)])+ctx for ctx in keys))
        self.scalar_count=len(values)
        pairs=[(v[0],q) for v,q in zip(values,np.frombuffer(wire,'<u4').tolist(),strict=True)]
        self.defaults=pairs[:5]
        self.gain=dict(zip(keys,pairs[5:],strict=True))
        self.spikes=self.issued=self.max_rows=self.gain_calls=0
        self.max_error=self.total_error=0.

    def mass(self,b,a,s,h):
        need(0<=b<=385*Q and 0<a<=Q and 0<=s<=Q and 0<=h<=Q,'Q24 domain')
        oracle=nearest(nearest(b*a,Q)*(Q+8*s),Q+8*h)
        got=self.fn(b,a,s,h)
        need(oracle==got,'native mass')
        self.gain_calls+=1
        return got


class Cell:
    def __init__(self,model):
        self.model=model
        self.r=Reader(model.tab)
        self.fixed=defaultdict(dict)
        self.size=0

    def feed(self,x):
        need(type(x) is int and 0<=x<256 and self.r.t<385,'input')
        ctx=self.r.ctx
        j=self.r.t
        for k in range(2,len(ctx)+1):
            row=self.fixed[ctx[-k:]]
            if x not in row:self.size+=1
            last,v=row.get(x,(j,Q))
            row[x]=(j,self.model.h.apply(v,j-last,1))
            self.model.spikes+=1
        self.model.max_rows=max(self.size,self.model.max_rows)
        self.r.feed(x)

    def issue(self):
        ctx,mass,tots=self.r.issue()
        md=self.model
        weights={}
        normal=[1.,1.,1.,1.]
        for k in range(len(ctx),1,-1):
            key=ctx[-k:]
            row=self.fixed.get(key)
            if not row:continue
            need(mass.keys()==row.keys(),'decision mismatch')
            a,aq=md.gain.get(key,md.defaults[k-2])
            scale=a*(1<<(6-k))
            for v,(last,state) in row.items():
                # Use every witnessed successor. The next observation is not an argument.
                h=static(md.tab,ctx,v)
                s=h if key==ctx else static(md.tab,key,v)
                ratio=scale*((1+8*s)/(1+8*h))
                hit=md.h.apply(state,self.r.t-1-last,0)//(2*Q)
                charged=md.mass(hit,aq,round(Q*s),round(Q*h))/Q
                plain=mass[v]
                vals=tuple(z*ratio for z in plain)+(charged,)
                weights[v]=plain+vals
                for j,z in enumerate(vals):normal[j]+=z
            break
        need(weights.keys()==mass.keys(),'missing weights')
        md.issued+=1
        return ctx,weights,tots+tuple(normal)

    def losses(self,issued,target):
        ctx,weights,den=issued
        p=static(self.model.tab,ctx,target)
        extra=weights.get(target,(0.,)*7)
        probs=(p,)+tuple((p+x)/d for x,d in zip(extra,den,strict=True))
        need(len(probs)==len(ARMS) and min(probs)>0 and max(probs)<=1,'mass')
        values=[-math.log(z) for z in probs]
        e=abs(values[TREAT]-values[-1])
        self.model.max_error=max(self.model.max_error,e)
        self.model.total_error+=e
        return values


def stream(model,body,prefix=b''):
    need(2<=len(body) and len(body)+len(prefix)<=385,'stream extent')
    c=Cell(model)
    for x in prefix:c.feed(x)
    rows=[]
    for j in range(len(body)-1):
        c.feed(body[j])
        issued=c.issue()
        rows.append(c.losses(issued,body[j+1]))
    return np.asarray(rows,dtype=np.float64)
