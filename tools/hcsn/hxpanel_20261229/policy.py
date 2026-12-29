"""Two-level policy. Outcomes enter only after a forecast is read."""
import importlib.util
import math
import sys
import numpy as np
from ..main_delta8_20261229.reproduce import verify
from .native import U


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name]=m
    spec.loader.exec_module(m)
    return m


def expert(v):
    if not math.isfinite(v):
        raise ArithmeticError("nonfinite expert")
    return int(round(min(1.,max(0.,float(v)))*U))


class Features:
    def __init__(self, root):
        self.commit = verify(root)
        d = root/"tools/hcsn"
        self.hx = module("hx_renewal_window",d/"hx_renewal_20261229/model.py")
        theta = module("theta_boundary_window",d/"theta_memory_20261229/memory.py")
        self.memory = theta.from_tolerance(1e-6,rho=1.)
        self.channels = [self.hx.features(self.hx.kernel.BASE,x)["channels"] for x in (.125,.875)]
        self.anchor = [self.trace([i]*16)[:,0] for i in (0,1)]
        if np.min(np.abs(self.anchor[0]-self.anchor[1])) < 1e-6:
            raise ArithmeticError("boundary anchors coincide")

    def trace(self,y):
        b = np.array([.5,.5])
        result=[]
        for v in y:
            b = self.hx.frozen_step(b,self.channels[v],1.)["state"]
            result.append(b)
        return np.stack(result)

    def all(self,y):
        if not 1<=len(y)<=16 or any(type(k)!=int or k not in (0,1) for k in y):
            raise ValueError("binary history")
        z = self.memory.initial(.5)
        rows = []
        for i,(b,last) in enumerate(zip(self.trace(y)[:,0],y)):
            x = y[:i+1]
            avg = (sum(x)+1)/(len(x)+2)
            seq = [t for s,t in zip(x,x[1:]) if s==last]
            trans = (sum(seq)+4*avg)/(len(seq)+4)
            z = self.memory.lowpass_step(z,1.,value=last)
            mem = float(z@self.memory.weights)
            hx = (b-self.anchor[0][i])/(self.anchor[1][i]-self.anchor[0][i])
            rows.append(list(map(expert,[last,avg,trans,mem,hx,sum(x[-4:])/len(x[-4:])])))
        return rows


def predict(native,rows,y,inner=True,outer=True):
    if len(rows)!=len(y) or not rows:
        raise ValueError("forecast history")
    fixed = [U]*6
    wi,wo = fixed,[U]*2
    for i,forecast in enumerate(rows):
        target = y[i+1] if i+1<len(y) else None
        a,_ = native.fold(fixed,forecast,target)
        b,new_inner = native.fold(wi,forecast,target)
        value,new_outer = native.fold(wo,[a,b],target)
        if target is None:
            return dict(estimate=value,inner=wi,outer=wo,alternatives=[a,b])
        if outer:
            wo = new_outer
        if inner:
            wi = new_inner
    raise RuntimeError("missing forecast")
