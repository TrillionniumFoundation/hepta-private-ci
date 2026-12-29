"""Readout-independent nonlinear signed credit. All update inputs were observed by this tick."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import numpy as np

Q = 1<<20
SLOTS = 6


def check(v,label):
    if not v:
        raise ValueError(label)


def graph():
    sign = np.array([1,-1,1,-1])
    tables = np.stack([np.outer(sign,sign),np.ones((4,4)),np.eye(4)]).astype("<i8")
    return np.r_[np.array([Q*5//8,Q*7//8],"<i8"),tables.ravel()]


def digest(x):
    return sha256(x).hexdigest()


def divide(a,b):
    return np.sign(a)*(np.abs(a)//b)


def reference(rows):
    x,s,k,e,d = np.moveaxis(rows,-1,0)
    norm = Q*Q+e*s
    y = divide((x+k*e)*(Q*Q),np.where(k==0,Q*Q,norm))
    return np.stack([divide(y*d,Q),norm//Q],axis=-1)


class Native:
    def __init__(self,tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        path = Path(tmp)/"ordered.so"
        src = Path(__file__).with_name("ordered.hepta").read_bytes()
        r = build_core(assemble_program(src),path,backend="native",kind="shared",
                       foreign_buffer_exports=(("ordered",1<<20),))
        check(r["ok"] and digest(path.read_bytes())==r["artifact_sha256"],"HIA")
        self.info = {k:r[k] for k in ("target","core_sha256","artifact_sha256",
                     "implementation_sha256","machine_text_bytes","exports")}
        self.info["source_sha256"] = digest(src)
        self.lib = ct.CDLL(str(path.resolve()))
        self.fn = self.lib.ordered
        self.fn.argtypes = (ct.c_void_p,ct.c_uint64)*2
        self.fn.restype = ct.c_uint64
        self.words = 0

    def run(self,x):
        check(x.dtype=="<i8" and x.shape[-1]==5 and x.flags.c_contiguous and 0<x.nbytes<=1<<20,
              "native layout")
        limits = np.array([Q,Q,1,Q*5//8,Q*7//8])
        check(((x>=-limits)&(x<=limits)).all() and (x[...,4]>=0).all(),"integer domain")
        y = np.empty((*x.shape[:-1],2),"<i8")
        status = self.fn(x.ctypes.data,x.nbytes,y.ctypes.data,y.nbytes)
        check(not status and np.array_equal(y,reference(x)),"native arithmetic")
        self.words += y.size
        return y


class Ordered:
    def __init__(self,n,code,kernel=None,mode="full"):
        check(code.tobytes()==graph().tobytes() and code.shape==(50,) and code.dtype=="<i8",
              "structural parameters")
        self.tables = code[2:].reshape(3,4,4).transpose(1,0,2)
        self.eta,self.rho = code[:2]
        self.kernel = kernel
        self.m = np.zeros((n,3,4),"<i8")
        self.mass = np.full((n,3),Q//3,"<i8")
        self.slot = np.zeros((n,SLOTS),"i1")
        self.t = 0
        self.mode = mode

    def step(self,prior,mass,ev):
        n = len(ev)
        src = np.maximum(0,np.abs(ev)-1)
        pos = np.arange(n)
        sender = prior[pos,:,src]
        link = self.tables[src]
        rows = np.empty((*prior.shape,5),"<i8")
        rows[...,0] = prior
        rows[...,1] = sender[:,:,None]
        rows[...,2] = link
        rows[...,3] = (np.sign(ev).astype("<i8")*self.eta)[:,None,None]
        rows[...,4] = self.rho
        updates = reference(rows) if self.kernel is None else self.kernel.run(rows)
        post = updates[...,0]
        evidence = updates[:,:,0,1]
        weighted = mass*evidence
        normal = weighted.sum(axis=1,keepdims=True)
        new = np.maximum(1,(weighted*Q+normal//2)//normal)
        new = np.where(ev[:,None]!=0,new,mass)
        check((abs(post)<=Q).all() and np.all(new<=Q) and np.all(new>0),"posterior")
        return post,new

    def observe(self,obs,lag):
        t = self.t
        check(obs.shape==lag.shape==(len(self.m),4) and np.isin(obs,[-1,0,1]).all() and
              lag.dtype.kind=="i" and ((lag>=0)&(lag<SLOTS)).all(),"feedback")
        if t:
            self.slot[:,(t-1)%SLOTS] = 0
        for i in range(4):
            active = np.flatnonzero(obs[:,i])
            when = t-1-lag[active,i]
            check((when>=0).all() and not self.slot[active,when%SLOTS].any(),"duplicate source")
            self.slot[active,when%SLOTS] = obs[active,i]*(i+1)
        state,mass = self.m,self.mass
        for s in range(max(0,t-SLOTS),t):
            state,mass = self.step(state,mass,self.slot[:,s%SLOTS])
            if s==t-SLOTS:
                self.m,self.mass = state,mass
        self.t += 1
        if self.mode=="independent":
            mean = state[:,2]/Q
        elif self.mode=="static":
            mean = state.mean(axis=1)/Q
        else:
            mean = (state*mass[:,:,None]).sum(axis=1)/(Q*mass.sum(axis=1,keepdims=True))
        return .5+.5*(self.eta/Q)*mean
