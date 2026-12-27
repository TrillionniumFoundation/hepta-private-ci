"""Numerical proposals. bounds.verify is the only acceptance check."""
from itertools import combinations
import numpy as np
from .bounds import UNIT,WEIGHT,verify


def lattice(v):
    a = np.maximum(v,0.)
    a /= a.sum()
    out = [int(round(float(z)*WEIGHT)) for z in a]
    out[int(np.argmax(a))] += WEIGHT-sum(out)
    return out


def center(a):
    """Log barrier for min t with x in the simplex and x'A_s x < t."""
    n = a.shape[1]
    x = np.full(n,1/n)
    if n==1:
        return x
    t = max(x @ a @ x)+1.
    basis = np.vstack((np.eye(n-1),-np.ones(n-1)))
    # Last coordinate adjusts so the weights always sum to one.
    aa = basis.T @ a @ basis
    for j in range(13):
        mu = 10.**(-j)
        for _ in range(50):
            s = t-x @ a @ x
            r = mu/s
            obj = t-mu*(np.log(x).sum()+np.log(s).sum())
            g = np.r_[(-mu/x) @ basis,1.]
            h = np.zeros((n,n))
            h[:-1,:-1] = basis.T @ np.diag(mu/x**2) @ basis+2*(aa*r[:,None,None]).sum(axis=0)
            grad = np.column_stack((2*(a @ x) @ basis,-np.ones(len(s))))
            g += r @ grad
            h += grad.T @ ((r/s)[:,None]*grad)
            try:
                d = np.linalg.solve(h,-g)
            except np.linalg.LinAlgError:
                break
            dec = -g @ d
            if not np.isfinite(dec) or dec<=mu*1e-8:
                break
            step = 1.
            for _ in range(70):
                y = x + step*(basis @ d[:-1])
                u = t + step*d[-1]
                slack = u-y @ a @ y
                if min(y)>0 and min(slack)>0:
                    nxt = u-mu*(np.log(y).sum()+np.log(slack).sum())
                    if nxt<=obj-step*dec/5:
                        x,t = y,u
                        break
                step *= .5
            else:
                break
    return x


def dual(a,z):
    """Enumerate small supports in the tangent game, keeping a legal proposal."""
    table = (z @ a @ z)[:,None]-2*(a @ z)
    m,n = table.shape
    best = float("inf")
    for k in range(1,min(m,n)+1):
        for rows in combinations(range(m),k):
            game = table[list(rows)]
            for cols in combinations(range(n),k):
                if k==1:
                    p = np.ones(1)
                else:
                    block = game[:,cols].T
                    mat = np.vstack((np.ones(k),block[1:]-block[0]))
                    try:
                        p = np.linalg.solve(mat,np.eye(k)[0])
                    except np.linalg.LinAlgError:
                        continue
                    if min(p)<-1e-7 or not np.all(np.isfinite(p)):
                        continue
                    p = np.maximum(0.,p)
                    p /= p.sum()
                value = max(p @ game)
                if value<best:
                    best = value
                    solution = np.zeros(m)
                    solution[list(rows)] = p
    return solution


def propose(frames):
    a = np.array(frames,dtype=np.float64).mean(axis=1)/UNIT
    weights = lattice(center(a))
    z = np.asarray(weights)/WEIGHT
    mixture = lattice(dual(a,z))
    return dict(weights=weights,mixture=mixture,**verify(frames,weights,mixture))
