"""A residual write in the nullspace of every pairwise action contrast."""
from itertools import product
import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import nnls
from projection_select import p, tr

DIRECT = list(product((.5, 4.), (.01, .3), (.25, 2.)))
BP = list(product((.01, 1.), (.001, .01), (64, 256)))
MENU = {"cone": DIRECT, "joint": DIRECT, "all_bp": BP}
PENALTY = 1.e-7


def ortho(u):
    a = u[:-1]-u[-1]
    return np.eye(u.shape[1])-a.T @ np.linalg.solve(a @ a.T, a)


def metric(z):
    g = z.T @ z
    return g/(np.trace(g)/len(g))+.1*np.eye(len(g))


def reduced(Q, b):
    L = np.linalg.cholesky(Q+PENALTY*np.eye(len(Q)))
    v = solve_triangular(L,b,lower=True)
    return nnls(L.T,v,maxiter=10*len(Q))[0]


def gaps(h, u, winner):
    score = h @ u.T
    return score[np.arange(len(h)),winner,None]-score


def system(a,z,u,labels,d,margin,free=False):
    # Coalesce identical requests. We enforce the initial decision, not each label.
    _, idx = np.unique(np.column_stack([a.x,a.h]),axis=0,return_index=True)
    train = a.select(idx)
    unique = len(idx)
    gz = z.h @ u.T
    old = gz.argmax(1)
    initial = train.residual(d) @ u[labels].T
    winner = np.r_[labels[initial.argmax(1)],old]
    x = np.vstack((train.x,z.x))
    r = np.vstack((train.residual(d), z.residual(d)))
    b = -gaps(r,u,winner)
    b[:unique] += margin
    b[unique:] += .25*gaps(z.h,u,old)
    if free:
        g = gaps(r[:unique],u,winner[:unique])[:,labels]
        b[:unique,labels] = np.maximum(.5*g,1.e-3)-g
    else:
        b[:unique,labels] = -np.inf
    b[np.arange(len(x)),winner] = -np.inf
    return x,winner,b,unique


def solve(x, g, u, winner, b, budget=24, capacity=2048):
    # b[i,j] is margin minus original gap. -inf drops an inequality.
    # u already contains the contrast projection.
    tr.require(x.ndim == 2 and b.shape == (len(x),len(u)) and np.all(np.isfinite(x))
               and np.all(np.isfinite(u)) and np.all(np.isfinite(b) | np.isneginf(b)),
               "finite system")
    lift = np.linalg.solve(g,x.T)
    h = np.zeros((x.shape[1],u.shape[1]))
    n = np.arange(len(x))
    active = np.zeros_like(b,dtype=bool)
    steps = []
    dual = 0.
    for _ in range(budget):
        rem = b-gaps(x @ h,u,winner)
        rem[active] = -np.inf
        col = rem.argmax(1)
        rows = n[rem[n,col] > 1.e-9]
        if not len(rows) or active.sum()+len(rows) > capacity:
            break
        active[rows,col[rows]] = True
        i,j = np.nonzero(active)
        out = u[winner[i]]-u[j]
        Q = (x[i] @ lift[:,i]) * (out @ out.T)
        rhs = b[i,j]
        y = reduced(Q,rhs)
        h = lift[:,i] @ (y[:,None]*out)
        dual = float(rhs @ y -.5*y @ (Q @ y) -.5*PENALTY*(y@y))
        steps.append([len(i),int((y>0).sum())])
    rem = b-gaps(x @ h,u,winner)
    loss = np.maximum(rem,0)
    value = float(.5*np.sum(h*(g @ h))+.5*np.sum(loss*loss)/PENALTY)
    return h,dict(steps=steps, max_deficit=float(np.max(rem)), primal=value,
                  dual=dual, absolute_gap=value-dual)


def fit(a, enc, z, method, i):
    u = enc.net.unembed
    if method=="all_bp":
        inputs = p.Batch(a.x,a.h,a.eps,enc.labels[a.y])
        return p.bp(inputs,u,z.x,*BP[i]), {}
    tr.require(method in ("cone","joint"),"method")
    penalty, reg, margin = DIRECT[i]
    d = p.direct(a,enc.u,z.x,penalty,reg)
    x, winner, b, count = system(a,z,u,enc.labels,d,margin,method=="joint")
    response = u.copy()
    if method == "cone":
        response = u @ ortho(enc.u)
        response[enc.labels] = response[enc.labels[0]]
    h, report = solve(x,metric(z.x),response,winner,b)
    defect = float(np.max(np.abs(h @ (enc.u[:-1]-enc.u[-1]).T)))
    tr.require(method=="joint" or defect < 1.e-9,"action differences drifted")
    gap = b-gaps(x @ h,u,winner)
    report.update(contrast_error=defect,train_deficit=float(np.max(gap[:count])),
                  old_deficit=float(np.max(gap[count:])), base=p.digest(d), distinct=count,
                  correction=float(np.linalg.norm(h)))
    return d+h, report
