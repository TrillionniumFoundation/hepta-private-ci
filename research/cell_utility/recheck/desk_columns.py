"""Fit immutable per-class columns and compare with ridge and a shallow BP head."""
import base64
from hashlib import sha256
from itertools import permutations
from random import Random
import zlib
import numpy as np
from .desk_fit import accepted, collect, INDEX, route
from .desk_languages import load, paths
from .desk_proposals import sources
from .wide_peer import need
from .wide_archive import digest

ORDER = tuple(permutations(range(5)))
PERM = np.asarray(ORDER)
METHODS = ("unit","freq","ridge","distinct","bp","bp_equal","bp1","bp2","bp_equal1","bp_equal2")


def coordinates(kernel):
    vals,vec = np.linalg.eigh(kernel[:30])
    need(vals[0]>-1e-9,"positive semidefinite")
    keep = vals>1e-9
    b = vec[:,keep]
    sign = b[np.argmax(np.abs(b),axis=0),np.arange(b.shape[1])]
    b *= np.where(sign<0,-1,1)
    f = kernel@b/np.sqrt(vals[keep])
    need(np.max(np.abs(kernel-f@f[:30].T))<1e-8,"coordinates")
    return np.column_stack((f,np.ones(len(f))))


def prepare(args):
    source = sources(*args[3:])
    matrices = {}
    for k in "sqm":
        v = source[k+"_chat"]["basis"]
        raw = zlib.decompress(base64.b64decode(v["matrix"],validate=True))
        need(sha256(raw).hexdigest()==v["hash"],"kernel")
        matrices[k] = np.frombuffer(raw,dtype="<f8").reshape(120,30)
    matrices["three"] = sum(matrices.values())/3
    features = {k:coordinates(m) for k,m in matrices.items()}
    data = collect(*args)[2]
    lang,manifest = load(*args[3:])
    raw = data["words"]
    def text(g):
        return sorted(set(w for r in g for w in r[1:]))
    anchor = text(raw[:6])
    extra = text(lang)
    need(digest(anchor+text(raw[6:])+extra)==manifest["ordering"],"phrase ordering")
    cards = [(c,raw[f][1+i],raw[f][1+j]) for f,c,i,j in INDEX]
    labs = {}
    for j,log in enumerate(accepted(data,cards)[1:],1):
        wire,_,info = route(log)
        need(wire==(0,1) and info["loss"].count(0)==1,"unique route")
        y = np.zeros((30,5),np.int64)
        for row in log:
            for (c,l,r),a in row:
                y[anchor.index((l,r)[wire[c]]),a] += 1
        need(np.array_equal(y.max(1),y.sum(1)),"agreement")
        labs[j] = y
    groups = [sorted(extra.index(w) for w in row[1:]) for row in lang]
    need(sorted(sum(groups,[]))==list(range(60)),"partition")
    randomized = list(range(60))
    Random(8727).shuffle(randomized)
    scrambled = [sorted(randomized[i:i+5]) for i in range(0,60,5)]
    ids = [extra.index(lang[f][1+(j if c else i)]) for f,c,i,j in INDEX]
    environment = [(f,[(ids[k],t) for k,t in p]) for f,p in paths()]
    return features,labs,source["sem_rank"],groups,scrambled,environment


def train(x,lab,method):
    need(method in METHODS,"head")
    distinct = method in ("unit","distinct") or method.startswith("bp_equal")
    y = (lab>0).astype(float) if distinct else lab
    if method in ("unit","freq"):
        w = x.T@y
        d = np.linalg.norm(w,axis=0)
        return (w/np.where(d>0,d,1),)
    count = y.sum(1)
    if method in ("ridge","distinct"):
        a = x.T@(x*count[:,None])+4*np.eye(x.shape[1])
        return (np.linalg.solve(a,x.T@y),)
    seed = 8700+(int(method[-1]) if method[-1].isdigit() else 0)
    positive = count>0
    f = x[positive]
    y = y[positive]
    mass = count[positive,None]
    total = count.sum()
    need(total>0,"training rows")
    rng = np.random.default_rng(seed)
    d = f.shape[1]
    params = [rng.standard_normal((d,32))/np.sqrt(d),
              rng.standard_normal((32,5))/np.sqrt(32),np.zeros(5)]
    avg,var = [[np.zeros_like(t) for t in params] for _ in range(2)]
    for j in range(1,81):
        u,v,b = params
        h = np.tanh(f@u)
        logits = h@v+b
        p = np.exp(logits-logits.max(1,keepdims=True))
        dz = (mass*(p/p.sum(1,keepdims=True))-y)/total
        grads = (f.T@((dz@v.T)*(1-h*h)),h.T@dz,dz.sum(0))
        for k,g in enumerate(grads):
            avg[k] = .9*avg[k]+.1*g
            var[k] = .999*var[k]+.001*g*g
            params[k] -= .02*(avg[k]/(1-.9**j))/(np.sqrt(var[k]/(1-.999**j))+1e-8)
    return tuple(params)


def predict(x,model):
    if len(model)==1:
        return x@model[0]
    u,v,b = model
    return np.tanh(x@u)@v+b


def choose(scores):
    return np.argmax(scores-np.arange(5)*1e-10,axis=1)


def assign(scores,groups):
    ix = np.asarray(groups)
    need(scores.shape==(60,5) and ix.shape==(12,5) and
         np.array_equal(np.sort(ix.ravel()),np.arange(60)),"group index")
    need(np.isfinite(scores).all(),"finite")
    totals = scores[ix[:,None,:],PERM[None,:,:]].sum(axis=2)
    a = np.empty(60,int)
    a[ix] = PERM[totals.argmax(axis=1)]
    return a
