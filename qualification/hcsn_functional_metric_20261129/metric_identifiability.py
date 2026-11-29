"""Directional identification of a normalized shared-head metric at its parent."""
import json
import numpy as np


def query_scores(m):
    # All candidates use a single text vector e_0 and the three prescribed sets.
    m00=m[0,0]
    a=m[0,1:]
    b=np.diag(m)[1:]
    i,j=np.triu_indices(len(a),1)
    def normalized(numerator,denominator):
        return numerator/np.sqrt(m00*denominator)
    orth=normalized(a,b)
    single=normalized(m00+a,m00+2*a+b)
    pair=normalized(m00+a[i]+a[j],m00+2*(a[i]+a[j])+b[i]+b[j]+2*m[1+i,1+j])
    return orth,single,pair


def inverse_tangent(d,obs):
    # Quotient gauge is H00=0.
    orth,single,pair=obs
    i,j=np.triu_indices(d-1,1)
    h=np.zeros((d,d))
    h[0,1:]=h[1:,0]=orth
    diag=2*(orth-2**1.5*single)
    h[np.arange(1,d),np.arange(1,d)]=diag
    quadratic=2*(2*(orth[i]+orth[j])-3**1.5*pair)
    h[1+i,1+j]=h[1+j,1+i]=(quadratic-diag[i]-diag[j])/2
    return h


def check(d):
    rng=np.random.default_rng(20261129+d)
    h=rng.normal(size=(d,d))
    h=(h+h.T)/2
    h-=np.eye(d)*h[0,0]
    h/=np.linalg.norm(h,2)
    identity=np.eye(d)
    eps=2e-4
    def fd(scale):
        return [(p-m)/(2*scale) for p,m in zip(query_scores(identity+scale*h),
                                                query_scores(identity-scale*h),strict=True)]
    obs=[(4*fine-coarse)/3 for fine,coarse in zip(fd(eps/2),fd(eps),strict=True)]
    recovered=inverse_tangent(d,obs)
    err=np.max(np.abs(recovered-h))
    assert err<3e-10
    # Dropping the one pair probe on coordinates 1 and 2 makes their cross term invisible.
    perturbed=identity.copy()
    perturbed[1,2]=perturbed[2,1]=.3
    change=np.concatenate([a-b for a,b in zip(query_scores(perturbed),query_scores(identity),strict=True)])
    assert np.count_nonzero(np.abs(change)>1e-12)==1
    return dict(d=d,probes=len(change),differential_max_error=float(err),
                changed_scores_if_one_pair_omitted=int(np.count_nonzero(np.abs(change)>1e-12)),
                unique_omitted_unscaled_cos_change=float(np.max(np.abs(change))))


if __name__=="__main__":
    print(json.dumps([check(d) for d in (3,8,32,96)],indent=2))
