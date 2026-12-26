"""Deterministic receiver postprocessing. No identity, labels or fit data."""
import numpy as np

from ..position.protocol import decode, prior, restore
from ..source import check


# Flattened rows are reply, read, other tools, END. Each equality uses
# the previous nonterminal count and the next total.
A = np.array([[1,1,1,0,-1,-1,-1,-1,0,0,0,0],
              [0,0,0,0,1,1,1,0,-1,-1,-1,-1]],dtype=float)
DUAL = A.T @ np.linalg.inv(A @ A.T)
INTERIOR = np.repeat([16.,12.,9.],4)/9


def project(values):
    """Dual block ascent with a feasible primal and a gap certificate."""
    check(values.ndim==3 and values.shape[1:]==(3,4) and len(values)>0 and
          np.isfinite(values).all() and (values>=0).all(),"invalid position signal")
    z = values.reshape(-1,12).astype(float)
    mu = np.zeros_like(z)
    for step in range(1,2049):
        multipliers = (z+mu) @ DUAL
        slack = multipliers @ A-z
        mu = np.maximum(slack,0.)
        x = mu-slack
        violation = x @ A.T
        if np.max(abs(violation))<1e-11:
            # Remove any remaining affine residual, then move in a strictly
            # positive null direction enough to eliminate roundoff negatives.
            feasible = x-violation @ DUAL.T
            feasible += np.maximum(-feasible.min(axis=1,keepdims=True),0.)*INTERIOR
            gap = (.5*(feasible-x)**2+mu*feasible).sum(axis=1)
            residual = float(abs(feasible @ A.T).max())
            check(residual<1e-10 and feasible.min()>=0.,"infeasible approximation")
            check(gap.min()>=0. and gap.max()<1e-7,"dual gap")
            return feasible.reshape(values.shape),dict(max_gap=float(gap.max()),
                      max_residual=residual,iterations=step)
    raise ValueError("projection did not converge")


def share(values,fraction):
    check(fraction in (0.,.5,1.),"unregistered shrinkage")
    check(values.ndim==3 and values.shape[1:]==(3,4) and (values>=0).all(),
          "invalid counts")
    out = values.astype(float)
    x = out[:,:,:3]
    marginals = x.sum(axis=1,keepdims=True)
    total = marginals.sum(axis=2,keepdims=True)
    pooled = x.sum(axis=2,keepdims=True)*(marginals/np.maximum(total,1e-300))
    x += fraction*(pooled-x)
    check(x.min()>=0. and np.allclose(values.sum(axis=2),out.sum(axis=2),
          rtol=0,atol=1e-10),"lost position mass")
    return out


def forecasts(first,second,version):
    """Alternative deterministic readouts of the same pair of snapshots."""
    def unpack(messages):
        return np.stack([decode(raw,4,5,version) for raw in messages])
    a,b = unpack(first),unpack(second)
    check(a.shape==b.shape,"snapshot count")
    x,cert_x = project(a)
    y,cert_y = project(b)
    rows = {}
    for key,values in (("raw",a+b),("flow",x+y)):
        for label,mix in (("none",0.),("half",.5),("all",1.)):
            counts = share(values,mix)
            # Preserve the earlier reconstruction order byte for byte.
            decoded = restore(a)+restore(b) if key=="raw" and not mix else restore(counts)
            rows[key+"_"+label] = (prior(decoded),counts)
    return rows,{k:max(cert_x[k],cert_y[k]) for k in cert_x}
