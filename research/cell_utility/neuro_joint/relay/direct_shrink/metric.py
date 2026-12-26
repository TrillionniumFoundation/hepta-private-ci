"""Shrink a scaled local Gram toward its own measured diagonal without new messages."""
import numpy as np
from scipy.linalg import solve

from ..direct_lexical.diagnostic import signal
from ..model import check


SIGNS = np.random.default_rng(902173).choice([-1.,1.],256)
WEIGHT = dict(half=.5,full=1.,fliphalf=.5,flipfull=1.,labels=.5)
MODES = ("isotropic","diagonal",*WEIGHT)
PRIMARY = "half"
IDX = np.arange(17)


def estimate(x,n,g,mode):
    check(mode in MODES and x.ndim==2 and x.shape[1]==256 and 0<len(x)<n
          and g.shape==(256,) and np.isfinite(g).all(),"root inputs")
    if mode=="isotropic":
        diag = np.full(256,n/256.)
        return g/(4.+n/256.),diag
    factor = n/len(x)
    if mode=="diagonal":
        diag = factor*np.sum(x*x,axis=0)
        return g/(4.+diag),diag
    rho = WEIGHT[mode]
    gram = factor*(x.T@x)
    diag = np.diag(gram).copy()
    if mode.startswith("flip"):
        gram *= SIGNS[:,None]*SIGNS[None,:]
    gram *= rho
    np.fill_diagonal(gram,diag)
    system = gram.copy()
    system.flat[::257] += 4.
    return solve(system,g,assume_a="pos"),gram


def reference(rows):
    # Costly pooled diagnostic. Never passed to the estimator.
    residuals = [signal(a,y,IDX)[1] for a,y,_ in rows]
    x = np.concatenate([a[:,65:] for a,_,_ in rows])
    r = np.concatenate(residuals)
    gram = x.T@x
    target = x.T@r
    system = gram+4.*np.eye(256)
    optimum = solve(system,target,assume_a="pos")
    check(np.max(abs(system@optimum-target))<1.e-8,"pooled residual")
    return gram,optimum


def verify(oracle,g,proposal,installed,estimate):
    gram,optimum = oracle
    matrix = estimate if estimate.ndim==2 else np.diag(estimate)
    error = float(np.linalg.norm(matrix-gram)/max(np.linalg.norm(gram),1.e-30))
    residual = float(np.max(abs(matrix@proposal+4.*proposal-g)))
    check(residual<=1.e-8,"equation")
    d = installed-optimum
    gap = float(4.*(d@d)+d@(gram@d))
    check(gap>=0,"gap")
    return dict(matrix=error,equation=residual,gap=gap,
                rounding=float(np.max(abs(installed-proposal))))
