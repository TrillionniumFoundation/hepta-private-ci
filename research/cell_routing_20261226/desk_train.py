"""Matched frozen features and explicit parameter fitting, scoring and rank-one updates."""
import json

import numpy as np

from desk_cell import bp,direct,pick
from desk_fit_semantic import encode,feature,indices,samples,space
from desk_languages import DATA,TEXT
from desk_language_evidence import closed
from desk_panel import VISIBLE,digest,episodes,require
from desk_trial import accepted,streams
from open_decoder import BASE

LABELS = np.eye(5)
TEST = slice(60,None)
MODE = "rank"
METHODS = ("solve","gradient","adam")
ORDER = tuple(range(768))


def sources(root=BASE):
    # Store each successful trajectory once, irrespective of its number of sponsors.
    flags,tables = streams(root,MODE)
    paths = list(episodes("train"))
    training = list(accepted(paths,flags,tables,"7"))
    controls = {c:(r,n,y) for c,r,n,y in samples(MODE,root)}
    require(controls["7"][0]==1,"orientation")
    batches = []
    for j,e in enumerate(training):
        if e is not None:
            p,y = e
            require(flags[j]!=0 and len(p)==len(y),"training stream")
            batches.append((j,flags[j],tuple(p),tuple(y)))
    require(len(batches)==89 and sum(len(p) for j,f,p,y in batches)==223,"demonstrations")
    rules = {}
    for r in range(4):
        phrase = indices(r,VISIBLE[:240]).tolist()
        rules[r] = [(f,tuple((phrase[i],a) for i,a in zip(p,y,strict=True))) for j,f,p,y in batches]
    for c in "1234567":
        r,n,y = controls[c]
        nx,yx = counts(rules[r],int(c))
        require(np.array_equal(n,nx) and np.array_equal(y,yx),"support-aware deduplication")
    return rules,controls,batches


def counts(batches,who):
    n = np.zeros(30,dtype=np.int64)
    y = np.zeros((30,5),dtype=np.int64)
    for f,events in batches:
        if f&who:
            for x,a in events:
                n[x]+=1
                y[x,a]+=1
    return n,y


def frozen(root=BASE):
    kernels,_,metadata = feature(True,root)
    spaces = {k:space(v)[0] for k,v in kernels.items()}
    policies = json.loads((root/"desk_sem_rank.json").read_bytes())
    return spaces,policies,metadata


def normal(x,n,y):
    require(x.shape[0]==len(n)==len(y)==30 and np.min(n)>=0,"anchor inputs")
    return x.T@(n[:,None]*x)+4*np.eye(x.shape[1]),x.T@y


def solve(x,n,y):
    a,b = normal(x,n,y)
    return np.linalg.solve(a,b)


def descent(x,n,y,reference=None):
    a,b = normal(x,n,y)
    eigen = np.linalg.eigvalsh(a)
    mu,L = eigen[0],eigen[-1]
    eta = 2/(mu+L)
    w = np.zeros_like(b)
    if reference is None:
        for _ in range(80):
            w += eta*(b-a@w)
        return w
    # Verify the first crossing, including any earlier nonmonotone coordinates.
    t = 0
    while np.max(np.abs(w-reference))>1e-8:
        w+=eta*(b-a@w)
        t+=1
        require(t<100000,"convergence")
    return t,float(mu),float(L),float(eta)


class Adam:
    def __init__(self,d):
        rng = np.random.Generator(np.random.PCG64(8700))
        self.w = [rng.normal(size=(d,32))/np.sqrt(d),rng.normal(size=(32,5))/np.sqrt(32),np.zeros(5)]
        self.m = [np.zeros_like(z) for z in self.w]
        self.v = [np.zeros_like(z) for z in self.w]
        self.t = 0

    def step(self,z,y,n,total):
        self.t+=1
        a,b,c = self.w
        h = np.tanh(z@a)
        raw = h@b+c
        p = np.exp(raw-raw.max(axis=1,keepdims=True))
        delta = (p/p.sum(axis=1,keepdims=True)*n-y)/total
        dx = (delta@b.T)*(1-h**2)
        for i,g in enumerate((z.T@dx,h.T@delta,delta.sum(axis=0))):
            self.m[i] = 0.9*self.m[i]+0.1*g
            self.v[i] = 0.999*self.v[i]+0.001*g*g
            self.w[i]-=0.02*(self.m[i]/(1-0.9**self.t))/(np.sqrt(self.v[i]/(1-0.999**self.t))+1e-8)

    def score(self,x):
        a,b,c = self.w
        return np.tanh(x@a)@b+c


def adam(x,n,y):
    pos = np.flatnonzero(n)
    state = Adam(x.shape[1])
    features,truth = x[pos],y[pos]
    mass,total = n[pos,None],n.sum()
    for _ in range(80):
        state.step(features,truth,mass,total)
    return state


def score(model,x):
    return model.score(x) if isinstance(model,Adam) else x@model


class Inverse:
    def __init__(self,d):
        self.P = np.eye(d)/4
        self.w = np.zeros((d,5))

    def step(self,x,a,sign=1):
        v = self.P@x
        denom = 1+sign*x@v
        require(denom>1e-10 and sign in (1,-1),"invertibility")
        mult = sign*v/denom
        self.w += mult[:,None]*(LABELS[a]-x@self.w)
        self.P -= mult[:,None]*v
        return float(denom)


def grade(predictions):
    require(len(predictions)==60,"held phrases")
    groups = []
    for row in DATA:
        ops = [int(predictions[TEXT.index(t)-60]) for t in row]
        groups.append(closed(ops))
    return [sum(w for w,c in groups),sum(c for w,c in groups)]


def audit(model,n,y,saved,key):
    x = model[:30]
    fit = solve(x,n,y)
    baseline = adam(x,n,y)
    slow = descent(x,n,y)
    old = direct(model,n,y)
    prior = bp(model,n,y)
    require(np.max(np.abs(model@fit-old))<1e-10 and np.array_equal(baseline.score(model),prior),"same fit")
    values = [fit,slow,baseline]
    tables = [pick(score(m,model)) for m in values]
    require([encode(tables[i],1) for i in (0,2)]==saved["7/"+key],"published decisions")
    ticks,lo,hi,step = descent(x,n,y,fit)
    residual = slow-fit
    a,b = normal(x,n,y)
    error = float(np.sum(residual*(a@residual))/2)
    return dict(convergence=[ticks,lo,hi,step],gradient_excess=error,
                gradient_error=float(np.max(np.abs(residual))),scores=[grade(p[TEST]) for p in tables],
                disagreements=[int(np.sum(t[TEST]!=tables[0][TEST])) for t in tables[1:]],
                train_hash=digest([n.tolist(),y.tolist()]))
