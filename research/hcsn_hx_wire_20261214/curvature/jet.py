"""Analytic second-variation encoder and supervised contrast-invariant projection bank."""
import sys
sys.dont_write_bytecode = True
import probe as q
import summarize_pairs as sp
import numpy as np

A = .62-.304*q.C1-.247*q.P1
F = .0988*q.P1
B = -.152*q.C2-.1235*q.P2
G = .0494*q.P2
METHODS = ("jet", "jet_no_recovery_curvature", "hx", "quadratic", "learn_curve",
           "tangent_square", "leak_square", "tanh_square", "raw_square")


def jet(u, w, b=B, g=G):
    """Coefficient of amplitude squared for a dense or diagonal recurrent matrix."""
    s = a = m = ds = da = dm = np.zeros_like(u[:, 0])
    wire = np.empty_like(u)
    for j in range(u.shape[1]):
        square = s*s
        rec = m*w if w.ndim==1 else m@w
        drec = dm*w if w.ndim==1 else dm@w
        ds, da = (A*ds+.38*da+.171*drec+b*square, F*ds+.848*da+g*square)
        dm = .35*dm+2.6*ds
        s, a = A*s+.38*a+.171*(u[:,j]+rec), F*s+.848*a
        m = .35*m+2.6*s
        wire[:, j] = dm
    return wire


def projected(kind, u, w):
    """Model output in the direction u=X@U, with self-recurrence w per cell."""
    if kind=="jet":
        return jet(u, w)
    if kind=="jet_no_recovery_curvature":
        return jet(u, w, g=0.)
    if kind=="raw_square":
        return u*u
    if kind in ("tangent_square","leak_square","tanh_square"):
        cell = dict(tangent_square="linear", leak_square="leak", tanh_square="tanh")[kind]
        return nonlinear(cell, u, w)**2
    if kind in ("hx","quadratic","learn_curve"):
        pos, neg = np.split(nonlinear(kind, np.concatenate((u,-u)), w), 2)
        return (pos+neg)*.5
    raise ValueError(kind)


def nonlinear(kind, u, w):
    s = a = m = np.zeros_like(u[:, 0])
    wire = np.empty_like(u)
    for j in range(u.shape[1]):
        v = np.tanh(u[:, j]+w*m)
        if kind=="tanh":
            m = v
        else:
            c, r, *_ = q.forces(kind, s, 1.)
            s, a = .62*s+.38*(-.8*c-.65*r+a+.45*v), .848*a+.0988*r
            m = .35*m+2.6*s
        wire[:, j] = m
    return wire


def bank(x, y):
    # For a class k, u maximizes absolute difference in mean token energy
    # against the overall training sample. Retain the top two eigendirections.
    e = x.transpose(0,2,1)@x/x.shape[1]
    total = e.mean(0)
    directions = []
    for k in range(10):
        d, v = np.linalg.eigh(e[y==k].mean(0)-total)
        directions.extend(v[:, np.argsort(-abs(d))[:2]].T)
    return np.tile(np.stack(directions,1), (1, 3)), np.repeat([-1.,0.,.5],20)


def features(kind, u, w, pad):
    x = np.pad(u, ((0,0),(0,int(pad)),(0,0))) if pad else u
    z = projected(kind, x, w)
    # A zero-padded final raw token has no energy. Use the last real raw token.
    if pad and kind=="raw_square":
        z = z[:, :-1]
    return np.stack([z.mean(1), z[:,-1]], -1)


def select(feats, y, h=16):
    n = len(y)
    flat = feats.reshape(n,-1)
    z = (flat-flat.mean(0))/(flat.std(0)+1e-12)
    gram = z.T@z + .003*n*np.eye(z.shape[1])
    c = z.T@(y-y.mean(0))
    remaining = list(range(feats.shape[1]))
    cols, chosen, scores = [], [], []
    for _ in range(h):
        # Schur-complement gain of adding both columns for candidate k.
        if cols:
            L = gram[np.ix_(cols,cols)]
            proj = np.linalg.solve(L, gram[cols])
            residual = c-proj.T@c[cols]
            schur = gram-proj.T@gram[cols]
        else:
            residual, schur = c, gram
        candidates = []
        for k in remaining:
            a = [2*k, 2*k+1]
            add = residual[a]
            gain = np.sum(add*np.linalg.solve(schur[np.ix_(a,a)],add))
            candidates.append(float(gain))
        best = max(candidates)
        # Rank ties deterministically, notably equal raw features at different w.
        idx = next(i for i,v in enumerate(candidates) if best-v <= 1.e-10)
        k = remaining.pop(idx)
        chosen.append(k)
        cols.extend([2*k, 2*k+1])
        scores.append(candidates[idx])
    total = np.sum(c[cols]*np.linalg.solve(gram[np.ix_(cols,cols)], c[cols]))
    np.testing.assert_allclose(sum(scores),total,atol=1e-8,rtol=0)
    return chosen, total


def lda(features, y):
    mu, sd = features.mean(0), features.std(0)+1e-12
    z = (features-mu)/sd
    centroids = (y.T@z)/y.sum(0)[:,None]
    e = z-y@centroids
    w = np.linalg.solve(e.T@e/len(y)+.002*np.eye(z.shape[1]),centroids.T)
    b = np.log(y.mean(0))-.5*(w*centroids.T).sum(0)-mu@(w/sd[:,None])
    return w/sd[:,None], b


def replay(model, x):
    """Deploy a saved jet cell. x uses the common training normalization."""
    u = x@np.asarray(model["win"])
    f = features("jet", u, np.asarray(model["w"]), model["pad"])
    return f.reshape(len(x), -1)@np.asarray(model["out"]) + np.asarray(model["bias"])


def fit(kind, data, bank_u, bank_w, pad):
    (x,y,_), (_,_,_), (t,target,_) = data
    labels = np.eye(10)[y]
    expanded = features(kind, x@bank_u, bank_w, pad)
    take, gain = select(expanded, labels)
    U, w = bank_u[:, take], bank_w[take]
    f = features(kind, x@U, w, pad).reshape(len(y), -1)
    np.testing.assert_allclose(f, expanded[:,take].reshape(len(y),-1), atol=1e-12)
    weight, bias = lda(f, labels)
    def predict(x):
        return features(kind, x@U, w, pad).reshape(len(x), -1)@weight+bias
    test = predict(t)
    flip = predict(-t)
    np.testing.assert_allclose(test,flip,rtol=1e-11,atol=1e-9)
    r = q.exp.metrics(test, target, None)
    r.update(modes=take, gain=float(gain), parameters=U.size+w.size+weight.size+bias.size,
             max_flip_logit_error=float(np.max(abs(test-flip))))
    if kind=="jet":
        r["model"] = dict(win=U.tolist(),w=w.tolist(),pad=pad,out=weight.tolist(),bias=bias.tolist())
        np.testing.assert_array_equal(replay(r["model"], t), test)
    return r


def diff(i, j, groups):
    def bits(r):
        return np.unpackbits(np.frombuffer(bytes.fromhex(r["correct"]), np.uint8))[:r["n"]].astype(int)
    delta = bits(i)-bits(j)
    g = groups if groups is not None else np.arange(len(delta))
    levels, count = np.unique(g,return_counts=True)
    assert np.all(count == count[0])
    counts = np.array([delta[g==k].sum() for k in levels])
    rng = np.random.default_rng(9191)
    ids = rng.integers(len(levels), size=(20000, len(levels)), dtype=np.uint16)
    interval = np.quantile(counts[ids].mean(1)/count[0], [.025,.975])
    return dict(delta=float(delta.mean()), ci=interval.tolist(), p=sp.signflip(counts))


def verify():
    rng = np.random.default_rng(456)
    x = rng.normal(size=(20, 8, 6))
    w = np.linspace(-1.,.5,x.shape[-1])
    p = dict(win=np.eye(len(w)), w=np.diag(w), b=np.zeros(len(w)),
             out=rng.normal(size=(2*len(w), 10)), bias=np.zeros(10))
    for k in ("hx","quadratic","learn_curve","leak","linear","tanh"):
        np.testing.assert_allclose(nonlinear(k, x, w), q.run(k,p,x)[2], atol=1e-13)
    dense = rng.normal(0., .18, (len(w),len(w)))
    eps = .001
    raw = q.run("hx", dict(p, w=dense), np.concatenate([x,-x])*eps)[2]
    estimated = sum(np.split(raw,2))/(2*eps**2)
    target = jet(x,dense)
    assert np.linalg.norm(estimated-target)/np.linalg.norm(target)<1e-4
    h = jet(x, w)
    ratios = {}
    for s in (1.,.5,.25,.125,.0625,.03125,.015625,.0078125,.00390625,.001953125):
        hx = projected("hx", s*x, w)/s**2
        generic = projected("quadratic", s*x, w)/s**2
        ratios[s] = [float(np.linalg.norm(z-h)/np.linalg.norm(h)) for z in (hx,generic)]
        np.testing.assert_allclose(jet(s*x, w), s**2*h, atol=2e-14)
        np.testing.assert_allclose(jet(x, w, 2*B,2*G), 2*h, atol=2e-14)
    assert max(ratios[min(ratios)])<1e-4
    return ratios


def main():
    rows = dict(coefficients=dict(A=A,F=F,B=B,G=G), relative_error=verify(), runs={})
    print(rows["relative_error"],flush=True)
    for name in ("digits","audio"):
        data = q.exp.load_data(name, q.HERE.parents[1]/"audio")
        u, w = bank(*data[0][:2])
        for pad in (False,True):
            key = name+("_tail" if pad else "_plain")
            r = {k: fit(k,data,u,w,pad) for k in METHODS}
            comparisons = {i+"-"+j: diff(r[i],r[j],data[-1][-1])
                           for i in ("hx","jet") for j in METHODS if i!=j and (i,j)!=("jet","hx")}
            rows["runs"][key] = dict(models=r, comparisons=comparisons)
            print(key,{k:round(v["acc"]*100,2) for k,v in r.items()},flush=True)
    sp.holm([r for s in rows["runs"].values() for r in s["comparisons"].values()])
    q.save(q.HERE/"jet.json", rows)


if __name__=="__main__":
    main()
