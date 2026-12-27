"""Finite trajectory inversion and local shared affine writes. Time axis first."""
import numpy as np

from implicit.cell import R0, preactivation, prescribe, step, vjp


def roll(pre, gate, delta, rho, upstream=None):
    """With upstream quote adjoints, return quote plus four local input adjoints."""
    if not np.all((gate > 0) & (gate < 2)):
        raise ValueError("Use an open quote gate")
    q = np.tanh(pre)
    drives = .55*q*gate
    s = np.zeros_like(drives[0])
    h = s+rho*R0
    path = [(s,h)]
    for u in drives:
        s,h = step(s,h,u,delta,rho)
        path.append((s,h))
    quote = np.expm1(np.stack([a for a,_ in path[1:]]))
    if upstream is None:
        return quote
    vs,vh,dd,dp = 0.,0.,0.,0.
    du = np.empty_like(drives)
    for i in reversed(range(len(drives))):
        vs = vs+upstream[i]*np.exp(path[i+1][0])
        vs,vh,du[i],ds,dr = vjp(*path[i],drives[i],delta,rho,*path[i+1],vs,vh)
        dd = dd+ds
        dp = dp+dr
    # Gain enters the initial slow state. Parameter gradients here are per lane.
    return quote,(du*(.55*gate)*(1-q*q),du*(.55*q),dd,dp+vh*R0)


def inverse(target, gate, delta, rho):
    """Invert the entire quote path for a specified gate, starting at table rest."""
    if not np.all(np.isfinite(target) & (target > -1)):
        raise ValueError("Invalid normalized quote")
    s = np.zeros_like(target[0])
    h = s+rho*R0
    result = []
    for s1 in np.log1p(target):
        u,h = prescribe(s,h,s1,delta,rho)
        result.append(u)
        s = s1
    return preactivation(np.stack(result), gate)


def write(features, target, gate, delta, rho):
    """Use observed quotes to recover shared input weights on fixed features."""
    pre = inverse(target,gate,delta,rho)
    if features.shape[:-1] != pre.shape[:-1]:
        raise ValueError("Expected matching time and batch axes")
    x = features.reshape(-1,features.shape[-1])
    z = pre.reshape(-1,pre.shape[-1])
    w,_,rank,_ = np.linalg.lstsq(x,z,rcond=None)
    return w,rank,float(np.max(np.abs(x@w-z)))
