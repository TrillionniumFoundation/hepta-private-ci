"""Explicit quadratic/ReLU growth from a fixed lexical residual and random controls."""
from itertools import product
import json

import numpy as np
from scipy.sparse.linalg import LinearOperator,eigsh

from dialogue_fit import digest
from lexical_fit import cg,clock
from prefix import HERE,require

NAMES = ["_".join(a) for a in product(("raw","scaled"),("spectral","random"),("square","relu"))]
STEPS = (4,8,16,32,64,128)
WIDTH = 16
SEED = 52829


def direction_operator(x,residual,mu,d):
    n,p = x.shape
    b = x.T@residual
    diagonal = ((1-2*mu)*b+(mu*mu)*residual.sum())*(d*d)
    calls = [0]
    def matvec(v):
        calls[0] += 1
        v = np.asarray(v).reshape(p)
        w = d*v
        y = residual*(x@w-mu@w)
        return (d*(x.T@y-mu*y.sum())-diagonal*v)/n
    return LinearOperator((p,p),matvec=matvec,rmatvec=matvec,dtype=float),calls


def choose(x,r,mu,d,kind,width=WIDTH):
    n,p = x.shape
    rng = np.random.default_rng(SEED)
    start = clock()
    if kind=="spectral":
        op,calls = direction_operator(x,r,mu,d)
        v0 = rng.normal(size=p)
        v0[-1] = 0
        vals,vec = eigsh(op,k=width,which="LM",v0=v0,tol=1e-6,maxiter=500,ncv=2*width+8)
        order = np.argsort(-np.abs(vals),kind="stable")
        vec,vals = vec[:,order],vals[order]
        cost = calls[0]
    else:
        require(kind=="random","direction")
        raw = rng.normal(size=(p,width))
        raw[-1] = 0
        vec = np.linalg.qr(raw,mode="reduced")[0]
        cost = 0
    vec *= np.sign(vec[np.abs(vec).argmax(0),np.arange(width)])
    used = clock()-start
    report = dict(operator_calls=cost)
    orth = float(np.max(np.abs(vec.T@vec-np.eye(width))))
    require(orth<1e-9 and np.max(np.abs(vec[-1]))<1e-8,"orthogonal directions")
    report["orthogonal_error"] = orth
    if kind=="spectral":
        res = np.linalg.norm(op@vec-vec*vals,axis=0)/np.abs(vals)
        require(np.isfinite(res).all() and np.max(res)<1e-5,"spectral residual")
        report.update(eigenvalues=vals.tolist(),residuals=res.tolist(),check_calls=calls[0]-cost)
    return vec,report,used


def lift(mu,d,u,activation):
    projection = d[:,None]*u
    if activation=="square":
        linear = (1-2*mu)[:,None]*projection**2
        linear[-1] += (mu*mu)@(projection**2)
    else:
        require(activation=="relu","activation")
        linear = np.zeros_like(projection)
    projection[-1] -= mu@projection
    return projection,linear


def unscaled(x,projection,linear,activation):
    z = x@projection
    return z*z-x@linear if activation=="square" else np.maximum(z,0)


def standardize(raw,linear):
    mean = raw.mean(0)
    sd = raw.std(0)
    inv = np.divide(1.,sd,out=np.zeros_like(sd),where=sd>1e-14)
    correction = linear.copy()
    correction[-1] += mean
    return (raw-mean)*inv,mean,inv,correction


def fold(w,v,projection,inv,correction):
    out = v*inv
    return [w-correction@out,projection,out]


def evaluate(x,params,activation):
    w,u,v = params
    z = x@u
    return x@w+(z*z if activation=="square" else np.maximum(z,0))@v


def joint(x,h,y,steps=STEPS):
    p = x.shape[1]
    d = np.r_[np.asarray(x.sum(0)).ravel(),(h*h).sum(0)]+4
    r = np.r_[x.T@y,h.T@y]
    w = np.zeros_like(r)
    q = r/d
    rho = q@r
    for k in range(1,max(steps)+1):
        a = x@q[:p]+h@q[p:]
        aq = np.r_[x.T@a,h.T@a]+4*q
        alpha = rho/(q@aq)
        require(np.isfinite(alpha) and rho>0 and alpha>0,"normal equations")
        w += alpha*q
        r -= alpha*aq
        if k in steps:
            yield k,w[:p],w[p:]
        z = r/d
        new = z@r
        q = z+(new/rho)*q
        rho = new


def initial(x,y,sources):
    w = next(cg(x,y,sources,"diagonal",(16,)))[1][0]
    r = y-x@w
    return w,r


def check_base(w):
    prior = json.loads((HERE/"lexical_fit1.json").read_bytes())
    require(digest([w])==prior["methods"]["diagonal"]["parameters"]["picked"],"initial solution")
