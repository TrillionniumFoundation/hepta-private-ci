"""Test which parts of the second variation matter, including training-speaker deletion."""
import sys
sys.dont_write_bytecode = True
import probe as q
import jet
import summarize_pairs as sp
import numpy as np
from itertools import combinations

VARIANTS = ("jet", "zero_G", "rounded", "two_leaks", "square_m", "square_s", "poly_kernel")


def linear_filter(drive, w, a, f, gain, recovery):
    """The same three-state linear dynamical system with a separate drive vector."""
    s = z = m = np.zeros_like(drive[:,0])
    state, wire = np.empty_like(drive), np.empty_like(drive)
    for j in range(drive.shape[1]):
        u = drive[:,j]
        s, z = a*s+.38*z+.171*w*m+gain*u, f*s+.848*z+recovery*u
        m = .35*m+2.6*s
        state[:,j], wire[:,j] = s, m
    return state, wire


def cascade(kind, u, w):
    a, f, b, g = jet.A, jet.F, jet.B, jet.G
    if kind=="zero_G":
        g = 0.
    elif kind=="rounded":
        a, f, b, g = .75, -.15, 1., 0.
    elif kind=="two_leaks":
        a, f, b, g = .62, 0., 1., 0.
    elif kind not in ("jet","square_m","square_s"):
        raise ValueError(kind)
    s, m = linear_filter(u,w,a,f,.171,0.)
    if kind=="square_m":
        z = m**2
    elif kind=="square_s":
        z = s**2
    else:
        # With an extra zero frame, the first second-order output is zero.
        # Delaying by one sample is exact, including the original final input.
        second = linear_filter(s*s,w,a,f,b,g)[1]
        z = np.pad(second,((0,0),(1,0),(0,0)))
    return np.stack([z.mean(1),z[:,-1]], axis=-1)


def test_factorization():
    rng = np.random.default_rng(3482)
    x = rng.normal(size=(19,8,5))
    w = np.array([-1.,-.5,0.,.25,.5])
    full = jet.features("jet",x,w,True)
    np.testing.assert_allclose(cascade("jet",x,w),full,atol=1e-14)
    errors = []
    # Independently evaluate the unrolled Volterra kernel in impulse coordinates.
    for i, v in enumerate(w):
        M = np.array([[jet.A, .38, .171*v], [jet.F,.848,0.],
                      [2.6*jet.A,.988,.35+.4446*v]])
        d = np.array([.171,0.,.4446])
        h = np.array([jet.B,jet.G,2.6*jet.B])
        e = np.array([(np.linalg.matrix_power(M,j)@d)[0] for j in range(x.shape[1])])
        k = np.array([(np.linalg.matrix_power(M,j)@h)[2] for j in range(x.shape[1])])
        z = np.zeros((len(x),x.shape[1]+1))
        for pos, row in enumerate(x[:,:,i]):
            current = np.convolve(row,e)[:len(row)]**2
            z[pos,1:] = np.convolve(current,k)[:len(row)]
        errors.append(float(abs(np.stack([z.mean(1),z[:,-1]],1)-full[:,i]).max()))
    assert max(errors)<1e-13
    return errors


def fit(kind, x, y, test, U, w):
    labels = np.eye(10)[y]
    if kind=="poly_kernel":
        train = x.reshape(len(y),-1)
        scale = (train**2).sum(1).mean()
        K = (train@train.T/scale)**2
        mu = labels.mean(0)
        coef = np.linalg.solve(K+.05*np.eye(len(K)), labels-mu)
        return (test.reshape(len(test),-1)@train.T/scale)**2@coef+mu
    f = cascade(kind,x@U,w)
    picks, _ = jet.select(f,labels)
    weight, bias = jet.lda(f[:,picks].reshape(len(y),-1),labels)
    v = cascade(kind,test@U[:,picks],w[picks]).reshape(len(test),-1)
    return v@weight+bias


def run(x, y, test, labels):
    U, w = jet.bank(x,y)
    out = {}
    for kind in VARIANTS:
        logits = fit(kind,x,y,test,U,w)
        assert np.isfinite(logits).all()
        ok = logits.argmax(1)==labels
        out[kind] = np.packbits(ok).tobytes().hex()
    return out


def scores(r, n):
    return np.unpackbits(np.frombuffer(bytes.fromhex(r), np.uint8))[:n].astype(int)


def stats(runs, groups):
    n = len(groups)
    levels, counts = np.unique(groups, return_counts=True)
    assert np.all(counts==counts[0])
    z = {k:np.stack([scores(r[k],n) for r in runs]) for k in VARIANTS}
    summary = {k:float(a.mean()) for k,a in z.items()}
    comparisons = {}
    rng = np.random.default_rng(9191)
    ids = rng.integers(len(levels),size=(20000,len(levels)),dtype=np.uint16)
    for k in VARIANTS[1:]:
        delta = z["jet"]-z[k]
        d = np.array([delta[:,groups==g].sum() for g in levels])
        boot = d[ids].mean(1)/len(runs)/counts[0]
        comparisons[k] = dict(delta=float(delta.mean()), p=sp.signflip(d),
                              ci=np.quantile(boot,[.025,.975]).tolist())
    return dict(accuracy=summary, contrasts=comparisons)


def main():
    import json
    previous = json.loads((q.HERE/"jet.json").read_text())["runs"]
    out = dict(volterra_errors=test_factorization(), results={}, summary={})
    for name in ("digits","audio"):
        data = q.exp.load_data(name, q.HERE.parents[1]/"audio")
        (x,y,g),_,(test,labels,groups) = data
        if name=="digits":
            sets = [("digits",x,y,test)]
            groups = np.arange(len(test))
        else:
            # Only delete speakers from the original training set. Fit normalization
            # afresh from the raw panel in every subset. Test speakers stay fixed.
            with np.load(q.HERE.parents[1]/"audio"/"new_cal.npz") as d:
                a = d["x"].astype(float)
            with np.load(q.HERE.parents[1]/"audio"/"new_test.npz") as d:
                b = d["x"].astype(float)
            sets = []
            for n in (1,2,3,4):
                for subset in combinations(np.unique(g),n):
                    mask = np.isin(g, subset)
                    mu, sd = a[mask].mean((0,1)), a[mask].std((0,1))+1.e-6
                    key = "audio_"+str(n)+"_"+"-".join(str(v) for v in subset)
                    sets.append((key,(a[mask]-mu)/sd,y[mask],(b-mu)/sd))
        for key,u,v,t in sets:
            fit_rows = out["results"][key] = run(u,v,t,labels)
            if len(u)==len(x):
                for k,ref in (("jet","jet"),("zero_G","jet_no_recovery_curvature")):
                    assert fit_rows[k]==previous[name+"_tail"]["models"][ref]["correct"]
        if name=="audio":
            for n in (1,2,3,4):
                prefix = "audio_"+str(n)
                out["summary"][prefix] = stats([r for k,r in out["results"].items()
                                                if k.startswith(prefix+"_")],groups)
        else:
            out["summary"]["digits"] = stats([out["results"]["digits"]],groups)
    sp.holm([r for s in out["summary"].values() for r in s["contrasts"].values()])
    for k,s in out["summary"].items():
        print(k,{a:round(100*b,2) for a,b in s["accuracy"].items()})
    q.save(q.HERE/"factor.json",out)


if __name__=="__main__":
    main()
