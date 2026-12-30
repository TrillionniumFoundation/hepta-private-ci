"""Independent numerical checks and two-step separation certificate."""
import sys
sys.dont_write_bytecode = True
import probe as q
import numpy as np
from flow import HX0, exact, _CALL, _PANIC


def exact_second(x):
    """Compute C'', P'' from the financial ODE and differentiated image formula."""
    u = HX0
    e, ex = u._equity(x)
    source = u.delta*u.B*np.exp(x)-(1-u.tax)*u.C + u.bond(x)-u.p
    exx = (u.r*e-u.a*u.sigma**2*ex-source)/(.5*u.sigma**2)
    cxx = u.B*exx/(u.B+e)**2-2*u.B*ex**2/(u.B+e)**3
    h, hx, diff = u._terms(x, 0.)
    z = u._z(0.)
    w = np.exp(-.5*(x/u.s+u.a*u.s)**2)
    hxx = -u.a*hx + z*(u.a*diff+z*h) + np.sqrt(2/np.pi)/u.s*(x/u.s**2+u.a)*w
    pxx = 2*((1-h)*hxx-hx*hx)
    return np.array([cxx, pxx])


def bounds(width):
    # On each open Hermite interval the second derivative is affine.
    extrema = []
    for j, (l, r) in enumerate(zip(_CALL.x[:-1], _CALL.x[1:])):
        lo, hi = max(l, q.D-width), min(r, q.D+width)
        if hi < lo:
            continue
        for x in [lo, hi]:
            dd = [6*sp.c[0, j]*(x-l)+2*sp.c[1, j] for sp in (_CALL, _PANIC)]
            extrema.append(-.304*dd[0]-.247*dd[1])
    return np.min(extrema), np.max(extrema)


def separation():
    # First pulse +/-u, second token 0. No recurrence from m, only internal state.
    u = np.array([.05, -.05, .1, -.1])
    s = .171*np.tanh(u)
    lo, hi = bounds(max(abs(s)))
    small = 1.3*hi*s[0]**2
    large = 1.3*lo*s[2]**2
    assert large > small > 0
    cut = (large+small)/2
    beta = .35+.62-.304*q.C1-.247*q.P1
    p = dict(win=np.ones((1,1)), w=np.zeros((1,1)), b=np.zeros(1),
             out=np.array([[-2*beta], [1+beta]]), bias=np.zeros(1))
    x = np.stack([u, np.zeros_like(u)], -1)[:, :, None]
    hx = q.run("hx", p, x)[0][:, 0]
    odd = q.run("linear", p, x)[0][:, 0]
    np.testing.assert_allclose(odd, 0, atol=2e-15)
    raw = q.flow.run("hx", p, x, kernel=exact)[0][:, 0]
    assert np.all(np.maximum(hx, raw)[:2]<cut) and np.all(np.minimum(hx, raw)[2:]>cut)
    second = exact_second(q.D)
    expected = -2.6*.171**2*(.304*q.C2+.247*q.P2)
    observed = []
    for h in (1e-2,1e-3,1e-4):
        plus, minus = q.run("hx", p, x[:2]*(h/.05))[0][:, 0]
        observed.append((plus+minus)/h**2)
    np.testing.assert_allclose(observed[-1], expected, atol=1e-7)
    for x0 in (.05,.2,.32,.5,1.,2.):
        h = 1.e-5
        difference = (np.array(exact(x0+h)[2:])-np.array(exact(x0-h)[2:]))/(2*h)
        np.testing.assert_allclose(exact_second(x0), difference, atol=2e-8)
    return dict(u=u.tolist(), hermite_C2_P2=[q.C2,q.P2], reference_C2_P2=second.tolist(),
                score_second=expected, score_second_finite_diffs=observed,
                beta=beta, curvature_min=lo, curvature_max=hi, low_upper=small,
                high_lower=large, threshold=cut, hx=hx.tolist(), raw=raw.tolist(),
                tangent=odd.tolist())


def gradients():
    rng = np.random.default_rng(983226)
    x = rng.normal(size=(5, 8, 3))
    dy = rng.normal(size=(len(x), 10))
    errors = {}
    for k in q.METHODS:
        p = q.init(k, d=3, seed=29, h=4)
        p["b"][:] = [-.3, .6, .13, -.22]
        z, g, wire = q.run(k, p, x, dy=dy)
        if k in q.OFFSET:
            pk = p if k!="tanh" else dict(input=p["win"], rec=p["w"], offset=p["b"],
                                         out=p["out"], bias=p["bias"])
            backend = q.baselines if k=="tanh" else q.flow
            logit, _, grad, _ = backend.run(k, pk, x, dy)
            np.testing.assert_allclose(z, logit, atol=5.e-13, rtol=0)
            for name in g:
                key = dict(win="input", w="rec", b="offset").get(name, name) if k=="tanh" else name
                np.testing.assert_allclose(g[name], grad[key], atol=5.e-13, rtol=0)
        if k.startswith("odd_") or k=="even_pool":
            zr, _, wr = q.run(k, p, -x)
            np.testing.assert_allclose(wr, -wire, atol=1e-14)
            np.testing.assert_allclose(zr, z if k=="even_pool" else -z, atol=1e-14)
        per = {}
        for name, a in p.items():
            delta = np.empty_like(a)
            for i in np.ndindex(a.shape):
                val, step = a[i], 2e-6
                a[i] = val+step
                plus = q.run(k, p, x)[0]
                a[i] = val-step
                minus = q.run(k, p, x)[0]
                a[i] = val
                delta[i] = np.sum((plus-minus)*dy)/(2*step)
            per[name] = float(np.max(abs(delta-g[name])))
        assert max(per.values()) < 1.e-7, (k, per)
        errors[k] = per
    return errors


if __name__ == "__main__":
    out = dict(witness=separation(), grad_max_abs=gradients())
    print(out["witness"])
    print("largest gradient discrepancy", max(max(t.values()) for t in out["grad_max_abs"].values()))
    q.save(q.HERE/"verified.json", out)
