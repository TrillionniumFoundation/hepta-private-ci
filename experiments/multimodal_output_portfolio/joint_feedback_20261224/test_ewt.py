"""Independent likelihood, KKT, Hessian, data boundary and sparse table checks."""
import numpy as np
import torch
from scipy.optimize import minimize
from bounded_risk import curve, PRIMARY
from ewt_count import propose, prior
from ewt_data import normalize, TIMES
from ewt_fit import loss, Language, D
from ewt_link import constants, bayes, regret, undo, evaluate, LEVEL
from resource_opt import require


def test_link():
    rng = np.random.default_rng(61778)
    p = np.vstack((rng.dirichlet(np.ones(27)*.5, 48), np.eye(27), np.ones(27)/27))
    q = rng.dirichlet(np.ones(27)*.6, len(p))
    a = bayes(p)
    require((a[p == 0] == 0).all() and np.array_equal(p[:48].argmax(1), a[:48].argmax(1)), "support")
    diff, kl = regret(p, q)
    lower, upper = constants()
    require((diff > lower*kl).all() and (diff < upper*kl).all(), "Bregman bounds")
    errors, curvatures = [], []
    for i in range(6):
        r = p[i]
        # Scale by the square root of the reference law to condition rare coordinates.
        unit = np.sqrt(r)
        def f(u):
            v = unit*u
            val, g, _ = evaluate(v)
            return r @ val, -unit*r*g/(LEVEL*v)
        opt = minimize(f, unit, method="SLSQP", bounds=[(1.e-15, 1./a) for a in unit],
                       constraints=[dict(type="eq", fun=lambda v: v @ unit-1., jac=lambda v: unit)],
                       jac=True, options=dict(maxiter=500, ftol=1.e-12))
        require(opt.success, "cross-check")
        errors.append(abs(f(a[i]/unit)[0]-opt.fun))
        _, g, h = evaluate(a[i])
        v = r*(np.linspace(-1., 1., len(r))-r @ np.linspace(-1., 1., len(r)))
        weight = r*g/(1.+h/(g*LEVEL))
        u = v/r
        expected = weight @ ((u-weight @ u/weight.sum())**2)/LEVEL
        d = .0001
        gradient = evaluate(bayes(np.stack((r+d*v, r-d*v))))[0]
        actual = (gradient[1]-gradient[0]) @ v/(2*d)
        curvatures.append(abs(actual-expected))
    require(max(errors) < 1.e-8 and max(curvatures) < 1.e-8, "independent optimization")
    return dict(lower=lower, upper=upper, samples=len(p), min_ratio=float(min(diff/kl)),
                max_ratio=float(max(diff/kl)), solver=max(errors), curvature=max(curvatures),
                roundtrip=float(abs(undo(a)-p).max()))


def test_train():
    torch.manual_seed(201)
    x = torch.randn(13, 4, 8, 27, dtype=D, requires_grad=True)
    y = torch.randint(27, (13, 8))
    z = loss(x, y, True)
    p = x.detach().softmax(-1).numpy()
    one = np.eye(27)[y.numpy()][:, None]
    q = (p*one).sum(-1)
    c, g, _ = curve(1.+np.log(q)/LEVEL, .5, PRIMARY)
    z.backward()
    exact = g[..., None]*(p-one)/(q.size*LEVEL)
    grad = float(abs(exact-x.grad.numpy()).max())
    require(grad < 1.e-13 and abs(z.detach().item()-c.mean()) < 1.e-13, "derivative")
    for body in ("leak", "centered"):
        model = Language(body, 61778)
        p = model(y)
        for j, t in enumerate(TIMES):
            other = y.clone()
            other[:, t:] = (other[:, t:]+1) % 27
            require(torch.equal(model(other)[:, j], p[:, j]), "future")
    return grad


def test_count():
    require(normalize("A.. 234    'Hello_, B?") == "a hello b", "normalization")
    rng = np.random.default_rng(1780)
    x = rng.integers(0, 4, (777, 16), dtype=np.uint8)
    worst = 0.
    for t in TIMES:
        v = x[:24, :t].copy()
        v[-1] = 26
        p = propose(x, v)
        for i, row in enumerate(v):
            q = prior(x)
            for k in range(1, t+1):
                use = np.all(x[:, t-k:t] == row[-k:], axis=1)
                hist = np.eye(27)[x[use, 8:]].sum(0)
                q = (hist+12.*q)/(use.sum()+12.)
            worst = max(worst, float(abs(p[i]-q).max()))
    require(worst < 1.e-13, "suffix recovery")
    return worst


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(dict(link=test_link(), score=test_train(), count=test_count()))
