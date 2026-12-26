"""Compress supervised quadratic forms into shared separable spatiotemporal atoms."""
import sys
sys.dont_write_bytecode = True
import probe as q
import jet
import summarize_pairs as sp
import json
from itertools import combinations
from time import thread_time
import numpy as np

WIDTH = 24
METHODS = ("square", "hx", "hx_small", "tanh", "rational", "smooth_abs")


def basis(x, y):
    n,t,d = x.shape
    v = x.reshape(n,-1)
    scale = (v*v).sum(1).mean()
    K = (v@v.T/scale)**2
    priors = y.mean(0)
    target = y-priors
    coeff = np.linalg.solve(K+.05*np.eye(n),target)
    forms = [(v.T*s)@v/scale**2 for s in coeff.T]
    contrasts = [(v.T*s)@v/scale**2 for s in target.T]
    np.testing.assert_allclose(K@coeff, np.stack([((v@M)*v).sum(1) for M in forms],1),atol=1e-11)
    sources = [(M,6) for M in forms+contrasts]
    sources.extend((forms[i]-forms[j],2) for i,j in combinations(range(10),2))
    temporal, spatial = [], []
    for M, k in sources:
        values, vectors = np.linalg.eigh(M)
        for z in vectors[:, np.argsort(-abs(values))[:k]].T:
            # The first singular vector pair gives a best rank-one approximation
            # to this direction up to a scale, subsequently set by training RMS.
            a, _, b = np.linalg.svd(z.reshape(t,d), full_matrices=False)
            temporal.append(a[:,0])
            spatial.append(b[0])
    time = np.stack(temporal,1)
    feat = np.stack(spatial,1)
    rms = np.sqrt(np.mean(project(x,time,feat)**2,axis=0))
    assert np.all(rms>1e-8)
    return time, feat/rms, forms, priors


def project(x, a, b):
    return ((x@b)*a).sum(1)


def response(k, z):
    if k=="square":
        return z*z
    if k=="tanh":
        return np.tanh(z)**2
    if k=="rational":
        return z*z/(1+z*z)
    if k=="smooth_abs":
        return np.sqrt(.01+z*z)-.1
    if k in ("hx","hx_small"):
        s = .171*np.tanh(z*(.01 if k=="hx_small" else 1.))
        a, b = q.flow.forces(q.D+s)[:2]
        c, d = q.flow.forces(q.D-s)[:2]
        return 2.6*(-.304*((a+c)*.5-q.flow.C0)-.247*((b+d)*.5-q.flow.P0))
    raise ValueError(k)


def choose(f,y):
    n = len(f)
    v = (f-f.mean(0))/(f.std(0)+1e-12)
    gram = v.T@v+.003*n*np.eye(v.shape[1])
    c = v.T@(y-y.mean(0))
    schur, residual = gram.copy(), c.copy()
    take = []
    gain = 0.
    for _ in range(WIDTH):
        scores = (residual**2).sum(1)/np.maximum(schur.diagonal(),1e-12)
        scores[take] = -np.inf
        j = int(scores.argmax())
        gain += scores[j]
        g = schur[:,j].copy()
        residual -= np.outer(g, residual[j])/g[j]
        schur -= np.outer(g,g)/g[j]
        take.append(j)
    full = np.sum(c[take]*np.linalg.solve(gram[np.ix_(take,take)],c[take]))
    np.testing.assert_allclose(gain, full, atol=1e-9)
    return take


def replay(model, x):
    z = project(x,np.asarray(model["temporal"]),np.asarray(model["spatial"]))
    return response(model["kind"],z)@np.asarray(model["out"])+np.asarray(model["bias"])


def evaluate(data, previous):
    (x, labels, _),_,(t, target, groups) = data
    y = np.eye(10)[labels]
    start = thread_time()
    a, b, forms, priors = basis(x,y)
    duration = thread_time()-start
    v = t.reshape(len(t),-1)
    full = np.stack([((v@M)*v).sum(1) for M in forms],1)+priors
    oracle = q.exp.metrics(full,target,None)
    assert oracle["correct"]==previous
    z = project(x,a,b)
    rows, models = {}, {}
    chosen = None
    for kind in METHODS:
        f = response(kind,z)
        current = choose(f,y)
        if kind=="square":
            chosen = current
        for mode in ("own","fixed"):
            take = current if mode=="own" else chosen
            if mode=="fixed" and take==current:
                continue
            W, c = jet.lda(f[:,take],y)
            model = dict(temporal=a[:,take].tolist(),spatial=b[:,take].tolist(),
                         out=W.tolist(),bias=c.tolist(),kind=kind)
            logits = replay(model,t)
            np.testing.assert_allclose(logits,replay(model,-t),atol=1e-11)
            r = q.exp.metrics(logits,target,None)
            r.update(chosen=take, params=WIDTH*(t.shape[1]+t.shape[2]+10)+10)
            key = kind+"_"+mode
            rows[key] = r
            if mode=="own" and kind in ("square","hx"):
                models[key]=model
    comp = {k:jet.diff(rows["square_own"], r, groups)
            for k,r in dict(rows,poly_kernel=oracle).items() if k!="square_own"}
    return dict(candidates=a.shape[1], basis_cpu_s=duration, oracle=oracle, rows=rows,
                contrasts=comp, models=models)


def verify():
    rng = np.random.default_rng(316)
    z = rng.normal(size=(32,7))
    p = dict(win=np.eye(7), w=np.zeros((7,7)), b=np.zeros(7),
             out=np.ones((14,1)),bias=np.zeros(1))
    xx = np.stack((z,np.zeros_like(z)),1)
    m = q.run("hx",p,np.concatenate([xx,-xx]))[2]
    matched = sum(np.split(m[:,1],2))*.5
    np.testing.assert_allclose(matched, response("hx",z),atol=1.e-13)


def main():
    verify()
    previous = json.loads((q.HERE/"factor.json").read_text())["results"]
    out = {}
    for name in ("audio","digits"):
        key = next(k for k in previous if k.startswith("audio_4")) if name=="audio" else name
        data = q.exp.load_data(name,q.HERE.parents[1]/"audio")
        r = out[name] = evaluate(data, previous[key]["poly_kernel"])
        print(name,r["candidates"], {k:round(v["acc"]*100,2) for k,v in r["rows"].items()},flush=True)
    sp.holm([r for s in out.values() for r in s["contrasts"].values()])
    q.save(q.HERE/"compact.json",out)


if __name__=="__main__":
    main()
