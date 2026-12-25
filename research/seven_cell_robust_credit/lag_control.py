"""Two-horizon delayed feedback with a single shared coefficient and no lookahead."""
import ctypes as ct
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import sys

from candidate_image import Candidate,Streams
from event_data import Q,fixed
from event_fit import Targets,forward,ident
from fused_step import run
from offspring_core import MODES,rate
from pair_peer import image
from replay import HERE,digest,read,same
from write_adjoint import forecast

BIAS=1<<48
SCALE=1<<12
INVALID=(1<<64)-1
BINARY="99121d80392677e1901b9886a8e4904306412d68d3b63b0710d05d9dc07b3711"


class Kernels(Streams):
    def __init__(self,package,extension):
        self.owner=Candidate(package)
        super().__init__(self.owner)
        same((extension/"manifest.json").read_bytes(),(HERE/"lag_kernel.json").read_bytes(),"manifest")
        spec=read("lag_kernel.json")["artifacts"]["lag_blend"]
        same(spec["source_sha256"],digest(HERE/"lag_blend.hepta"),"source")
        same(spec["elf"],BINARY,"registered binary")
        self.blend=image(extension/"lag_blend.so",spec,"lag_blend",self.owner.owned)
        self.blend.argtypes=[ct.c_uint64]*3
        self.extra=0
        self.pulses=0

    def scalar(self,x,y,u):
        if abs(x)>BIAS or abs(y)>BIAS or not 0<=u<=SCALE:
            raise ValueError("prediction domain")
        r=self.blend(x+BIAS,y+BIAS,u)-BIAS
        same(r,fixed((SCALE-u)*x+u*y,SCALE),"HIA convex combination")
        self.extra+=1
        return r

    def mix(self,d,e,u):
        q=fixed(SCALE*u.numerator,u.denominator)
        return [self.scalar(x,y,q) for x,y in zip(d,e,strict=True)]


def boundaries(api):
    values=(-BIAS,-BIAS+1,-3,-1,0,1,3,BIAS-1,BIAS)
    for x,y,u in product(values,values,range(SCALE+1)):
        api.scalar(x,y,u)
    for i,limit in enumerate((2*BIAS,2*BIAS,SCALE)):
        for z in (limit+1,INVALID):
            args=[0,0,0]
            args[i]=z
            same(api.blend(*args),INVALID,"invalid field")
    return dict(checked=api.extra,invalid=6)


def tracks(api,x,info,base):
    forecasts,cost={},{}
    a,b=info["a"],info["b"]
    for k in MODES:
        plan=base["baseline"][k]
        if k=="direct":
            p,c,_,_=forward(api,x,info,plan["option"],plan["weights"])
        else:
            rows,signature=run(api,x,plan["option"],True)
            api.pulses+=len(x)-1
            p=[forecast(v,m,z,plan["weights"]) for v,(m,z,_,_,_) in zip(x,rows,strict=True)]
            c=[r[-1] for r in rows]
            same(ident([row[:4] for row in rows[:b]]),plan["states"],"selected states")
            if len(x)==b:
                same(signature,plan["frames"],"register returns")
        same(ident(p[:b]),plan["prefix"],"selected model")
        same(sum(c[a:b-4]),plan["calls"],"B calls")
        forecasts[k],cost[k]=p,c
    return forecasts,cost


def projection(a,b):
    if a<0:
        raise ValueError("curvature")
    return F(0) if a==0 else min(F(1),max(F(0),b/a))


def coefficients(d,e,y1,y4,scale):
    # Loss is a*u*u - 2*b*u + c. The two labels must be available.
    p,q=(F(t,Q) for t in d)
    x,z=F(e[0]-d[0],Q),F(e[1]-d[1],Q)
    l,r=y1-p,y4-q
    return ((x*x+z*z)/(4*scale),(x*l+z*r)/(4*scale),(l*l+r*r)/(4*scale))


def total(a,b,c,u):
    return (a*u-2*b)*u+c


def sum_terms(terms):
    return tuple(sum(row[i] for row in terms) for i in range(3))


def all_costs(target,scale,start,end,rows,calls):
    return {k:rate(target,p,sum(calls[k][start:end-4]),scale,start,end) for k,p in rows.items()}


def train_gate(api,x,y,info,base):
    a,b=info["a"],info["b"]
    scale=F(base["scale"])
    forecasts,calls=tracks(api,x,info,base)
    d,e=forecasts["direct"],forecasts["event"]
    cheaper=min(("direct","event"),key=lambda k:F(base["baseline"][k]["bill"]))
    center=int(cheaper=="event")
    terms=[coefficients(d[i],e[i],y[i+1],y[i+4],scale) for i in range(a,b-4)]
    h,g,c=sum_terms(terms)
    v=projection(1+h,center+g)
    blend=[api.mix(d[i],e[i],v) for i in range(a,b-4)]
    charges=sum(calls["direct"][a:b-4])+sum(calls["event"][a:b-4])+2*len(blend)
    measured=rate(Targets(y),[[0,0]]*a+blend,charges,scale,a,b)
    better=F(measured["bill"])<F(base["baseline"][cheaper]["bill"])
    return dict(endpoint=cheaper,v=str(v),bill=measured["bill"],prediction=measured["prediction"],
                admitted=better,rows=len(blend),ideal=str(total(h,g,c,v)/len(blend)))


class Delay:
    """Causal state. Only scalar observations through the current tick are supplied."""
    def __init__(self,v,scale):
        self.v,self.scale=v,scale
        self.h,self.g=F(1),v
        self.wait=[]
        self.paid=0
        self.tick=-1

    def observe(self,y):
        self.tick+=1
        if self.wait and self.wait[-1][0]==self.tick-1:
            self.wait[-1][3]=y
        if self.wait and self.wait[0][0]==self.tick-4:
            _,d,e,y1=self.wait.pop(0)
            a,b,_=coefficients(d,e,y1,y,self.scale)
            self.h+=a
            self.g+=b
            self.paid+=1
        return projection(self.h,self.g)

    def issue(self,d,e):
        if len(self.wait)>=4:
            raise ValueError("missing settlement")
        self.wait.append([self.tick,list(d),list(e),None])

    def checkpoint(self):
        pending=[[t,d,e,None if y is None else str(y)] for t,d,e,y in self.wait]
        return dict(v=str(self.v),scale=str(self.scale),h=str(self.h),g=str(self.g),
                    pending=pending,paid=self.paid,tick=self.tick)

    @classmethod
    def restore(cls,data):
        out=cls(F(data["v"]),F(data["scale"]))
        out.h,out.g=F(data["h"]),F(data["g"])
        out.paid,out.tick=data["paid"],data["tick"]
        out.wait=[[t,d,e,None if y is None else F(y)] for t,d,e,y in data["pending"]]
        return out


if __name__=="__main__":
    print(boundaries(Kernels(*(Path(p).resolve() for p in sys.argv[1:]))))
