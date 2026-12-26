"""Offline same-batch diagnostics. None of the remote rows enter root-side proposals."""
import numpy as np

from ..direct_roots.metric import lower
from ..direct_shards.fit import solve_model,stats
from ..model import check
from .observe import estimate,metric


FIELDS = ("curvature","clipped","local_equation","diagonal_l2","model_l2","gradient_l2",
          "propagated_model_l2","discrepancy_l2","effective_l2","truth_l2","ideal_curvature",
          "ideal_projection_l2","projection_l2","decomposition_l2")


def norm(v):
    return float(np.linalg.norm(v))


def diagnostics(rows,decoded,base,d,history,name):
    total = sum(len(y) for a,y in rows)
    obs = []
    for (a,y),owner in zip(rows[1:],decoded,strict=True):
        tau = 4.*len(y)/total
        check(tau==owner.penalty,"same ridge")
        beta,res = solve_model(stats(a[:,1:],y),tau)
        check(res<1e-8,"local residual")
        gram = a.T@a
        eq = a.T@(a@beta-y)+tau*beta
        check(norm(eq)<1e-7,"equation residual")
        obs.append((a,y,beta,gram,eq))
    floor,steps = [],[]
    for seq,(x,packets) in enumerate(history,1):
        current = metric(base,decoded,x,packets,seq,name)
        floor.append(lower(current,d))
        scratch = []
        for i,(owner,data,payload) in enumerate(zip(decoded,obs,packets,strict=True),1):
            a,y,beta,gram,eq = data
            w,g,s,r,curvature,count = estimate(owner,x,payload,i,seq,name)
            true_grad = a.T@(a@x.astype(float)-y)
            delta = owner.beta-beta
            observed = g+owner.penalty*owner.beta
            target = gram@s
            propagated = gram@delta+owner.penalty*delta
            discrepancy = observed-target
            split = discrepancy-((g-true_grad)+propagated+eq)
            check(norm(split)<1e-7,"secant decomposition")
            ideal = float(np.sum((a@s)**2))
            ideal_w = target/np.sqrt(ideal) if ideal else np.zeros_like(target)
            diagonal = np.diag(gram)
            check(np.max(ideal_w**2-diagonal)<1e-7,"ideal projection")
            row = [curvature,count,norm(eq),norm(owner.diagonal-diagonal),norm(delta),
                   norm(g-true_grad),norm(propagated),norm(discrepancy),norm(r-target),
                   norm(target),ideal,norm(ideal_w),norm(ideal_w-w),norm(split)]
            check(len(row)==len(FIELDS) and np.isfinite(row).all(),"diagnostic")
            scratch.append(row)
        steps.append(scratch)
    return min(floor),steps
