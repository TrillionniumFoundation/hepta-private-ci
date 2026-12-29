"""Conservative ACT diagnostics. The configured margin is empirical, not a global bound."""
import numpy as np

from .engine import need


def ambiguous(logits,legal,tol):
    # A diagnostic threshold, not a certified bound on unseen recurrent trajectories.
    need(legal.dtype==bool and logits.shape==legal.shape and logits.shape[-1]==4
         and np.isfinite(logits).all() and np.isfinite(tol) and tol>=0,"scores")
    ranked = np.sort(np.concatenate([np.zeros_like(logits[...,:1]),
                                     np.where(legal,logits,-np.inf)],axis=-1),axis=-1)
    return ranked[...,-1]-ranked[...,-2]<=2*tol


def deferrals(logits,verify,legal,tol=2.e-5):
    need(logits.shape==verify.shape and np.isfinite(verify).all() and legal.dtype==bool,
         "verification")
    undecided = np.any(legal & (abs(verify)<=tol), axis=-1)
    return undecided | ambiguous(logits,legal & (verify>0),tol)
