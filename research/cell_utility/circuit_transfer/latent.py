"""Shared hidden factors from two public teacher streams, including a genuine ReLU BP control."""
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.linalg import cholesky,solve_triangular,svd

import symbol_relay as relay
from symbol_relay import f,st,check

D,K = 257,16
STEPS = (1,4,16,32,64,128,256)
SEEDS = (870,871)
LR = (.005,.02)
TARGETS = f.e.TARGETS
TOPICS = f.td.TOPICS
HERE = Path(__file__).resolve().parent


def digest(v):
    return sha256(v.astype("<i8").tobytes()).hexdigest()


def quantized(w):
    check(np.isfinite(w).all() and np.max(np.abs(w))<1e6,"weight")
    return np.rint(w*2**20).astype(np.int64)


@dataclass
class Table:
    x: np.ndarray
    y: np.ndarray
    names: tuple
    mapping: dict
    sites: np.ndarray
    endpoints: np.ndarray

    def local(self,teacher):
        k = len(self.names)
        return self.x[self.endpoints==teacher],self.y[self.endpoints==teacher,k*teacher:k*(teacher+1)]

    def pooled(self):
        a,b = np.hsplit(self.y,2)
        return self.x,a+b


def training(tape,topic,keep=15):
    rows,sites,who = [],[],[]
    pairs = [list(st.training(tape,topic,t,recipe="own")) for t in TARGETS]
    check(len(pairs)==2 and len(pairs[0])==len(pairs[1])==128,"tasks")
    for n,t in enumerate(TARGETS):
        for j,part in enumerate(st.training(tape,topic,t)):
            check(part==pairs[(n+j)%2][j],"same teacher mixture")
    for n,items in enumerate(pairs):
        for j,episode in enumerate(items):
            slot = relay.slot(j)
            if keep>>slot&1:
                rows.extend(st.unpack(v,j) for v in episode)
                sites.extend([slot]*len(episode))
                who.extend([n]*len(episode))
    actions = [v.event.name for v in rows]
    names = f.e.ORIGINAL+tuple(sorted(set(actions)-set(f.e.ORIGINAL)))
    table = f.repair(actions+[a for v in rows for a in v.history])
    x = f.select(f.design(rows,table),"CT").astype(float)
    y = np.zeros((len(rows),2*len(names)))
    y[np.arange(len(y)),[names.index(a)+len(names)*i for a,i in zip(actions,who,strict=True)]] = 1
    return Table(x,y,names,table,np.array(sites),np.array(who))


def moments(x,y):
    g = x.T@x
    g.flat[::len(g)+1] += 4
    return g,x.T@y


def reduce(a,h,k=K):
    """Solve the rank-constrained ridge problem in whitened coordinates."""
    l = cholesky(a,lower=True,check_finite=False)
    z = solve_triangular(l,h,lower=True,check_finite=False)
    u,s,vt = svd(z,full_matrices=False,check_finite=False,lapack_driver="gesdd")
    left,right = u[:,:k],vt[:k]
    low = np.sqrt(s[:k])
    sign = np.where(right[np.arange(len(right)),np.abs(right).argmax(1)]<0,-1.,1.)
    left = solve_triangular(l.T,left*(low*sign),lower=False,check_finite=False)
    right = right*(low*sign)[:,None]
    return left,right,s


def exact(x,y,k=K):
    return reduce(*moments(x,y),k)[:2]


def augmented(x,y):
    return np.vstack((x,2*np.eye(x.shape[1]))),np.vstack((y,np.zeros((x.shape[1],y.shape[1]))))


def start(d,k,seed):
    gen = np.random.Generator(np.random.PCG64(seed))
    return gen.normal(0.,1./np.sqrt(d),(d,K)),gen.normal(0.,1./np.sqrt(K),(K,k))


def derivatives(u,v,context,relu):
    a,b = context
    if relu:
        h = np.maximum(0.,a@u)
        residual = h@v-b
        du = a.T@((residual@v.T)*(h>0))
        dv = h.T@residual
    else:
        derivative = a@(u@v)-b
        du = derivative@v.T
        dv = u.T@derivative
    return du,dv


def fit(x,y,relu,seed,rate,stop=256):
    n = len(x)
    a,b = augmented(x,y) if relu else moments(x,y)
    u,v = start(x.shape[1],y.shape[1],seed)
    theta = np.concatenate((u,v.T))
    m = np.zeros_like(theta)
    second = np.zeros_like(theta)
    u,v = theta[:len(u)],theta[len(u):].T
    for j in range(1,stop+1):
        g1,g2 = derivatives(u,v,(a,b),relu)
        grad = np.concatenate((g1,g2.T))/n
        m *= .9
        m += .1*grad
        second *= .999
        second += .001*(grad*grad)
        theta -= (rate/(1-.9**j))*m/(np.sqrt(second/(1-.999**j))+1e-8)
        if j in STEPS or j==stop:
            yield j,(u.copy(),v.copy())


def logits(x,uv,relu):
    u,v = uv
    z = x@u
    return (np.maximum(0.,z) if relu else z)@v


def error(x,y,uv,relu=False):
    a,b = augmented(x,y)
    return float(np.square(logits(a,uv,relu)-b).sum())


def verification(x,y):
    a,h = moments(x,y)
    u,v,s = reduce(a,h)
    objective = error(x,y,(u,v))
    optimal = len(x)-float(s[:K]@s[:K])
    check(abs(objective-optimal)<1e-7,"training optimum")
    return dict(value=round(objective,7),gain=round(len(x)-optimal,7),
                extra=round(float(s[K:]@s[K:]),7),
                gap=round(float(s[K-1]-s[K]),7),active=int((s>1e-9).sum()))


def evaluate_input(tape,topic,teacher,tab,block):
    _,rows = st.evaluation(tape,topic,TARGETS[teacher],block)
    parts = tape["examples"][TARGETS[teacher]]
    lengths = np.array([len(ep) for key in sorted(tape["split"][topic][block]) for ep in parts[key]])
    check(lengths.min()>0 and sum(lengths)==len(rows),"lengths")
    x = f.select(f.design(rows,tab.mapping),"CT").astype(float)
    truth = np.array([tab.names.index(a) if a in tab.names else len(tab.names)
                      for a in (v.event.name for v in rows)])
    return x,truth,lengths


def measure(x,truth,lengths,uv,teacher,relu=False,joint=True):
    raw = logits(x,uv,relu)
    if joint:
        pieces = np.hsplit(raw,2)
        active,hidden = pieces[teacher],pieces[0]+pieces[1]
    else:
        active,hidden = raw,raw
    scores = []
    for result in (active,hidden):
        pred = quantized(result).argmax(axis=1)
        ok = pred==truth
        bounds = lengths.cumsum()-lengths
        per = np.add.reduceat(ok.astype(int),bounds)
        rate = sum(Q(int(n),int(d)) for n,d in zip(per,lengths,strict=True))/len(lengths)
        scores.append([str(rate),int(ok.sum()),int((ok&(truth>0)).sum()),
                       int((per==lengths).sum()),digest(pred)])
    return scores
