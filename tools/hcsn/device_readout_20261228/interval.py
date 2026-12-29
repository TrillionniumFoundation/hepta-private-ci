"""Sufficient condition for stable proposals under a bounded perturbation."""
import numpy as np


def certified(scores,verify,legal,epsilon=1.e-4):
    s,v=np.asarray(scores,float),np.asarray(verify,float)
    mask=np.asarray(legal)
    if s.shape!=v.shape or s.shape!=mask.shape or not s.ndim or s.shape[-1]!=4:
        raise ValueError('four lanes')
    if not (np.isin(mask,[0,1]).all() and np.isfinite(s).all()
            and np.isfinite(v).all() and np.isfinite(epsilon) and epsilon>=0):
        raise ValueError('domain')
    mask=mask.astype(bool)
    maybe=mask&(v > -epsilon)
    must=mask&(v > epsilon)
    # 0 = stay. -1 is an explicit unresolved status. No authority is granted.
    resolved=np.where(np.any(maybe&(s > -epsilon),axis=-1),-1,0)
    for j in range(4):
        possible=maybe.copy()
        possible[...,j]=False
        rival=np.where(possible,s,-np.inf).max(axis=-1)
        # Conservative outward rounding for the two independent error intervals.
        lo=np.nextafter(s[...,j]-epsilon,-np.inf)
        hi=np.nextafter(rival+epsilon,np.inf)
        wins=must[...,j]&(lo>0)&(lo>hi)
        resolved=np.where(wins,j+1,resolved)
    return resolved
