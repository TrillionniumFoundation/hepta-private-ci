"""Training-only ray scan conditional on the OLMo2 post-MLP RMSNorm."""
import torch
import numpy as np
from fractions import Fraction as F
def exact_obstruction(res,g,u,w):
    # Check the ideal post-norm support certificate using exact dyadics.
    d=[F(float(a))-F(float(b)) for a,b in zip(u,w,strict=True)]
    intercept=sum(F(float(a))*b for a,b in zip(res,d,strict=True))
    bound_sq=len(d)*sum((F(float(a))*b)**2 for a,b in zip(g,d,strict=True))
    return intercept<0 and intercept**2>bound_sq
@torch.no_grad()
def ray(m,z,k,on,output,ids):
    assert len(output)==1 and len(ids)==k and set(ids)=={0}
    j=int(output[0])
    norm=m.layer.post_feedforward_layernorm
    g=norm.weight.float().numpy()
    axis=on[j].astype(float)*g.astype(float)
    axis/=np.linalg.norm(axis)
    r=z[1][:k].float().numpy()
    u=m.proj(z[0][:k]).float().numpy()
    scale=np.linalg.norm(u.astype(float),axis=1)
    assert (scale>0).all()
    steps=np.r_[0.,np.exp2(np.arange(-12,13,dtype=float)/2)]
    amplitudes=steps[:,None]*scale[None,:]
    scores=[]
    for amp in amplitudes:
        val=(torch.from_numpy(u.astype(float)+amp[:,None]*axis[None,:])).bfloat16()
        raw=z[1][:k]+norm(val)
        out=m.out(m.norm(raw)).float()
        base=out[:,j].clone()
        out[:,j]=-torch.inf
        scores.append((base-out.amax(1)).numpy())
    gaps=np.array(scores)
    assert np.isfinite(gaps).all()
    ok=gaps>=1.
    hit=ok.any(0)
    q=np.where(hit,ok.argmax(0),gaps.argmax(0))
    y=amplitudes[q,np.arange(k)]
    # A negative support limit implies a competing vocabulary item wins
    # against every possible pre-norm edit in exact real arithmetic.
    rejected=0
    minlim=np.full(k,np.inf)
    for a in range(0,len(on),4096):
        b=on[a:a+4096].astype(float)
        d=on[j].astype(float)-b
        bound=r.astype(float)@d.T+np.sqrt(m.h)*np.linalg.norm(d*g,axis=1)[None,:]
        if a<=j<a+len(b):bound[:,j-a]=np.inf
        minlim=np.minimum(minlim,bound.min(1))
    for row in range(k):
        if minlim[row]<0:
            d=on[j].astype(float)-on.astype(float)
            bound=r[row].astype(float)@d.T+np.sqrt(m.h)*np.linalg.norm(d*g,axis=1)
            c=int(bound.argmin())
            if exact_obstruction(r[row],g,on[j],on[c]):rejected+=1
    return axis[None,:],y[:,None],dict(n=k,unmet=int((~hit).sum()),range=[float(y.min()),float(y.max())],
          ideal_blocked=rejected,min_support=float(minlim.min()),steps=len(steps),
          finite_ray_best_min=float(gaps.max(0).min()))
