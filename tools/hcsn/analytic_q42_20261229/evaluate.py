"""CPU readout of the frozen positive spectral edits. All dot products checked as integers."""
from pathlib import Path
import ctypes as ct
import json
import math
import random
import sys
import tempfile
from itertools import pairwise,accumulate
from fractions import Fraction as R
import numpy as np
from scipy.special import erfcx

from .plan import Q,N,PUB,OP,generate,compile_source,need,sha

LOCK="2300b996a5532bdfb86e3606692a7a00dfb54382570fe2b796e1f85be3f67753"
FREEZE="2dbb3449a23a1ce1c3051db793459b321849ebd1"
B=1<<21

def build(src,dest,hook=None):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    options=dict(foreign_buffer_exports=((hook,1208),)) if hook else {}
    raw=src.read_bytes()
    r=build_core(assemble_program(raw),dest,backend="native",kind="shared",**options)
    need(r["ok"] and r["artifact_sha256"]==sha(dest.read_bytes()),"emission")
    row={k:r[k] for k in ("artifact_sha256","core_sha256","target","profile","artifact_bytes",
                          "implementation_sha256","machine_text_bytes")}
    row["assembly"]=sha(raw)
    return ct.CDLL(str(dest.resolve())),row


def simplex(w):
    need(len(w)==N and all(type(x) is int and 0<x<=Q for x in w) and sum(w)==Q,"positive row")


def project(a,b,i):
    simplex(a);simplex(b)
    c=list(accumulate(R((8-i)*x+i*y,8) for x,y in zip(a,b)))
    w=[y-x for x,y in pairwise([0]+list(map(round,c)))]
    simplex(w)
    return w


def vector(v):
    return np.ascontiguousarray(v,dtype="<u8")


def exact(v):
    d,r=divmod(v,Q)
    return d+int(2*r>Q or (2*r==Q and d%2==1))


class Native:
    def __init__(self,d):
        self.write_lib,self.write_info=build(OP,Path(d)/"edit.so")
        self.read_lib,self.read_info=build(OP.with_name("dot.hepta"),Path(d)/"dot.so","exact_dot")
        self.fn=self.write_lib.edit_mass
        self.fn.argtypes=(ct.c_uint64,ct.c_uint64)
        self.fn.restype=ct.c_uint64
        self.dot=self.read_lib.exact_dot
        self.dot.argtypes=(ct.c_void_p,ct.c_uint64)*3
        self.dot.restype=ct.c_uint64

    def apply(self,w,delta):
        simplex(w)
        need(len(delta)==N and all(type(x) is int and -Q<=x<=Q for x in delta),"signed delta")
        target=[x+d for x,d in zip(w,delta)]
        simplex(target)
        # Keep the original row intact until all coefficients pass.
        z=[self.fn(x,d+Q) for x,d in zip(w,delta)]
        need(z==target,"write")
        simplex(z)
        return z

    def raw(self,w,h,n=32):
        a,b=vector(w),vector(h)
        z=np.full(6,0xbcbcbcbcbcbcbcbc,dtype="<u8")
        before=z.copy()
        need(0<=n<=32 and a.nbytes<=1208 and b.nbytes<=1208,"buffer extent")
        rc=self.dot(a.ctypes.data,a.nbytes,b.ctypes.data,b.nbytes,z.ctypes.data+8,n)
        need(z[0]==before[0] and z[-1]==before[-1] and (rc==0 or np.array_equal(z,before)),"canary")
        return rc,tuple(map(int,z[1:-1]))

    def run(self,w,features):
        simplex(w)
        results=[]
        for a in features:
            rc,(l,m,h,rounded)=self.raw(w,a)
            y=sum(x*int(b) for x,b in zip(w,a,strict=True))
            need(rc==0 and l<B and m<B and l+B*m+Q*h==y and rounded==exact(y),"dot disagreement")
            results.append((y/(Q*Q),rounded/Q))
        return np.array(results).T


def grid(rates,dates):
    x=np.exp(-np.outer(dates,rates))
    need(x.min()>=0 and x.max()<=1 and np.all(x[:,:-1]>=x[:,1:]),"monotone exponential")
    return x,vector(np.rint(x*Q))


def peak(x):
    return float(np.abs(x).max())


def run(root):
    need(sha((PUB/"LOCK.json").read_bytes())==LOCK,"freeze")
    for name,data in generate(root).items():
        need(data==(PUB/(name+".json")).read_bytes(),name)
    row=json.loads((PUB/"LOCK.json").read_bytes())
    r,base,u,y=compile_source(root)
    with tempfile.TemporaryDirectory() as d:
        h=Native(d)
        expected="5043e8e4e3d840c78aff96828614f79a9c5078fc5b0062b35d421b075ec2c77a"
        need(h.write_info["artifact_sha256"]==expected,"writer identity")
        old=row["base"]
        new=h.apply(old,row["delta"])
        need(new==row["coefficients"],"frozen edit")
        original=vector(old).tobytes()
        x,q=grid(r,[0.,.2])
        data=[]
        w=old
        for i in list(range(9))+list(range(7,-1,-1)):
            target=project(old,new,i)
            delta=[b-a for a,b in zip(w,target)]
            w=h.apply(w,delta)
            a=x@(np.array(w,dtype=float)/Q)
            val,visible=h.run(w,q)
            gap=peak(np.stack([a,val,visible])-np.array(y))
            data.append(dict(i=i,weight_sha=sha(vector(w).tobytes()),changed=sum(v!=0 for v in delta),
                             anchor=visible.tolist(),peak=gap))
        restored=vector(w).tobytes()==original
        need(restored and all(x["weight_sha"]==z["weight_sha"] for x,z in zip(data,reversed(data))),"restoration")
        rng=random.Random(row["seed"])
        dates=np.array([10**rng.uniform(-16,16) for _ in range(8192)])
        x,q=grid(r,dates)
        f=erfcx(np.sqrt(dates))+.05*dates*(dates-.2)/(1+dates)**3
        direct=x@u
        weight=x@(np.array(new,dtype=float)/Q)
        raw,shown=h.run(new,q)
        def metric(a):
            err=a-f
            return dict(peak=peak(err),sse=float(err@err))
        steps=dict(weight=peak(weight-direct),feature=peak(raw-weight),rounding=peak(shown-raw),all=peak(shown-direct))
        verdict=dict(anchors=max(s["peak"] for s in data)<=1e-12,precision=steps["all"]<1e-12,
                     approximation=peak(shown-f)<1e-6)
        return dict(freeze=FREEZE,writer=h.write_info,reader=h.read_info,positive_min=min(new),
                    edited=row["edited"],written_bytes=8*N,reversible=restored,sequence=data,
                    dots=len(dates)+len(data)*2,feature_dates_sha256=sha(dates.astype("<f8").tobytes()),
                    rounding_max=steps,f64=metric(direct),q42=metric(shown),checks=verdict,passed=all(verdict.values()))


if __name__=="__main__":
    result=run(Path(sys.argv[1]))
    print(json.dumps(result,indent=2))
    sys.exit(int(not result["passed"]))
