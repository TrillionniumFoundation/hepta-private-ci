"""A 64-square network and its unique multilinear polynomial on binary inputs."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

import numpy as np

from compact import RIDGE
from prefix import HERE,require

N = 64
D = 65
P = 2081
S = 679121
FIRST,SECOND = np.triu_indices(N,1)


@contextmanager
def compiled(info):
    with TemporaryDirectory() as t:
        lib = Path(t)/"counts.so"
        start = clock()
        subprocess.run(["g++","-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror",
                        str(HERE/"quadratic_counts.cc"),"-o",str(lib)],check=True)
        info["build_ns"] = clock()-start
        info["binary"] = sha256(lib.read_bytes()).hexdigest()
        api = ct.CDLL(str(lib))
        ptr,n = ct.c_void_p,ct.c_int
        api.accumulate64.argtypes = [ptr,ptr,n,ptr,n]
        api.expand64.argtypes = [ptr,n,ptr,n,ptr]
        for f in (api.accumulate64,api.expand64):
            f.restype = ct.c_int
        yield api


def moments(api,x,y):
    require(x.ndim==2 and x.shape==(len(y),D) and y.shape==(len(x),)
            and 1<=len(y)<=200000 and x.dtype==y.dtype==np.uint8,"integer rows")
    x,y = np.ascontiguousarray(x),np.ascontiguousarray(y)
    h = np.empty(S+P,dtype=np.uint32)
    require(api.accumulate64(x.ctypes.data,y.ctypes.data,len(y),h.ctypes.data,len(h))==0,"count")
    return h


def expand(api,h):
    require(h.shape==(S+P,) and h.dtype==np.uint32 and h.flags.c_contiguous, "counter format")
    gram,rhs = np.empty((P,P)),np.empty((P,1))
    require(api.expand64(h.ctypes.data,len(h),gram.ctypes.data,P,rhs.ctypes.data)==0,"expansion")
    require(np.array_equal(gram,gram.T) and np.array_equal(gram[:,N],gram.diagonal())
            and np.all(rhs[:,0]<=gram.diagonal()),"binary moments")
    return gram,rhs


def explicit(x):
    return np.column_stack((x,x[:,FIRST]*x[:,SECOND]))


def lift(theta):
    matrix = np.zeros((N,N))
    matrix[FIRST,SECOND] = theta[D:,0]/2
    matrix += matrix.T
    values,axes = np.linalg.eigh(matrix)
    return [theta[:D].copy(),np.vstack((axes,np.zeros((1,N)))),values[:,None]]


def canonical(params):
    w,u,v = params
    q = (u*v.T)@u.T
    main = w.ravel()+np.diag(q)
    main[:N] += q[:N,-1]+q[-1,:N]
    return np.concatenate((main,q[FIRST,SECOND]+q[SECOND,FIRST]))[:,None]


def penalty(params,kind):
    w,u,v = params
    if kind=="weights":
        return RIDGE/2*sum(float((a*a).sum()) for a in params),[RIDGE*a for a in params]
    require(kind=="coefficients","penalty")
    theta = canonical(params)
    h = RIDGE*theta[:,0]
    g = np.diag(h[:D])
    g[FIRST,SECOND] = h[D:]
    g[SECOND,FIRST] = h[D:]
    g[:-1,-1] = g[-1,:-1] = h[:N]
    gu = g@u
    return RIDGE/2*float((theta*theta).sum()),[h[:D,None],2*gu*v.T,
                                             np.sum(gu*u,axis=0)[:,None]]


def forward(x,params):
    w,u,v = params
    return x@w+(x@u)**2@v


def loss_grad(x,y,params,kind):
    w,u,v = params
    a = x@u
    z = a*a
    err = x@w+z@v-y
    pen,(gw,gu,gv) = penalty(params,kind)
    loss = float((err.T@err).item())/2+pen
    return loss,[x.T@err+gw,x.T@(2*a*err*v.T)+gu,z.T@err+gv]


def objective(x,y,params):
    delta = forward(x,params)-y
    v = canonical(params)
    return float((np.sum(delta*delta)+RIDGE*np.sum(v*v))/2)


def gradient_check():
    rng = np.random.default_rng(721)
    x = rng.integers(2,size=(17,D)).astype(float)
    x[:,-1] = 1
    y = rng.integers(2,size=(len(x),1)).astype(float)
    p = [rng.normal(0,.08,size=s) for s in [(D,1),(D,N),(N,1)]]
    require(np.allclose(explicit(x)@canonical(p),forward(x,p),atol=1e-11),"identity")
    result = {}
    for name in ("coefficients","weights"):
        value,grad = loss_grad(x,y,p,name)
        count = 0
        worst = 0.
        for i,a in enumerate(p):
            for k in {0,a.size-1,a.size//2,*rng.choice(a.size,12,replace=False)}:
                u = a.flat[k]
                vals = []
                for sign in (1,-1):
                    a.flat[k] = u+sign*1e-6
                    vals.append(loss_grad(x,y,p,name)[0])
                a.flat[k] = u
                error = abs((vals[0]-vals[1])*5e5-grad[i].flat[k])
                worst = max(worst,float(error))
                count += 1
        require(worst<5e-7,"gradient")
        result[name] = dict(count=count,max_error=worst,loss=value)
    return result
