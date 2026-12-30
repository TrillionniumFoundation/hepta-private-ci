"""One-shot row edits with an integer, per-entry robust certificate.
No gradient, inverse target transformation, optimization loop, or clipping of outputs.
"""
from fractions import Fraction as F
from dataclasses import dataclass
import numpy as np

Q=1<<24
R=1<<18
CAP=R//2


def need(ok,message):
    if not ok:raise ValueError(message)


@dataclass(frozen=True)
class Domain:
    center:F
    slope:F
    lower:F
    radius:F


def domain(mode,rule):
    need(mode in ('image','speech') and rule in ('convex','outer'),'profile')
    if mode=='image':
        return Domain(F(1,2),F(1,4),F(2,9) if rule=='convex' else F(8,81),
                      F(2,3) if rule=='convex' else F(2))
    return Domain(F(0),F(1),F(8,9) if rule=='convex' else F(32,81),
                  F(1,3) if rule=='convex' else F(1))


def prepare(mode,z,key,target,lengths,rule,eps):
    d=domain(mode,rule)
    z,key,target=map(lambda x:np.asarray(x,dtype=np.float64),(z,key,target))
    lengths=np.asarray(lengths)
    need(z.ndim==2 and z.shape==target.shape and z.shape[0]>0,'shape')
    n,m=z.shape
    need(key.shape==(n,) and lengths.shape==(n,) and lengths.dtype.kind in 'iu','key/length')
    need(np.all((lengths>=1)&(lengths<=m)),'valid prefixes')
    need(mode!='image' or np.all(lengths==m),'image requires full rows')
    valid=np.arange(m)<lengths[:,None]
    need(np.all(np.isfinite(z[valid])) and np.all(np.abs(z[valid])<=8),'preactivation')
    need(np.all(np.isfinite(key)) and np.all(np.abs(key)<=1),'hidden key')
    need(np.all(np.isfinite(target[valid])) and np.all(target[valid]<=1) and
         np.all(target[valid]>=(0. if mode=='image' else -1.)),'target')
    need(type(eps)==int and 1<=eps<=Q,'error in Q units')
    zi=np.rint(np.where(valid,z,0.)*Q).astype(np.int64)
    y=np.where(valid,target,0.)*Q
    # Rounding y toward a stricter requirement for both signs is done separately.
    A=np.abs(key)*Q
    al=np.floor(A).astype(np.int64)[:,None]
    ah=np.ceil(A).astype(np.int64)[:,None]
    s=np.sign(key).astype(np.int64)[:,None]
    return d,zi,y,valid,al,ah,s


def cap_for(tau,d):
    # Largest signed preactivation guaranteed to remain on the target's near side.
    a,b=d.slope,d.lower
    return np.where(tau>=0,tau*a.denominator//a.numerator,tau*b.denominator//b.numerator)


def propose(mode,z,key,target,lengths,rule='convex',eps=4):
    d,Z,T,valid,al,ah,s=prepare(mode,z,key,target,lengths,rule,eps)
    B=int(Q*d.radius)
    zero=np.zeros(Z.shape[1],np.int64)
    if np.any(valid&(np.abs(Z)+eps>B)):return zero,'parent_outside'
    active=valid&(s!=0)
    slots=np.any(active,axis=0)
    ans=zero.copy()
    for sign in (1,-1):
        u=s*sign
        tau=np.floor(u*T).astype(np.int64)-u*int(Q*d.center)
        room=np.minimum(B,cap_for(tau,d))-eps-u*Z
        upper=np.minimum(CAP,np.min(np.where(active,room*R//np.maximum(1,ah),CAP),axis=0))
        lower=np.max(np.where(active,(2*eps*R)//np.maximum(1,al)+1,1),axis=0)
        ok=slots&(upper>=lower)&np.all((al>0)|~active,axis=0)
        need(not np.any(ok&(ans!=0)),'both directions')
        ans[ok]=sign*upper[ok]
    return ans,'commit' if np.any(ans) else 'no_safe_movement'


def verify(mode,z,key,target,lengths,delta,rule='convex',eps=4):
    # Does not rerun the proposal. Cross-multiplies endpoint inequalities.
    d,Z,T,valid,al,ah,s=prepare(mode,z,key,target,lengths,rule,eps)
    delta=np.asarray(delta)
    need(delta.dtype.kind=='i' and delta.shape==(Z.shape[1],) and
         np.all((delta>=-CAP)&(delta<=CAP)),'integer budget')
    delta=delta.astype(np.int64)
    moved=valid&(s!=0)&(delta!=0)
    B=int(Q*d.radius)
    need(not np.any(valid&(np.abs(Z)+eps>B)),'outside parent')
    u=np.sign(delta)*s
    margin=al*np.abs(delta)-2*eps*R
    need(np.all(margin[moved]>0),'unseparated')
    top=(u*Z+eps)*R+ah*np.abs(delta)
    need(np.all(top[moved]<=B*R),'outside child')
    tau=np.floor(u*T).astype(np.int64)-u*int(Q*d.center)
    # For top>=0 use the upper derivative, otherwise the lower derivative.
    for region,k in [(top>=0,d.slope),(top<0,d.lower)]:
        mask=moved&region
        need(np.all(top[mask]*k.numerator<=tau[mask]*R*k.denominator),'overshoot')
    need(np.all(np.any(moved,axis=0)|(delta==0)),'unwitnessed modification')
    def ints(x):return tuple(map(int,x))
    # Exact integer sums, the squares do not fit int64.
    sq=[sum(v*v for v in ints(margin[i,moved[i]])) for i in range(len(Z))]
    gains=[F(q,(Q*R)**2*int(n))*d.lower**2 for q,n in zip(sq,lengths)]
    return dict(modified_rows=int(np.count_nonzero(delta)),valid_cells=int(valid.sum()),
                moving_cells=int(moved.sum()),smallest_net_units=int(margin[moved].min()) if moved.any() else None,
                gain=gains)


def edit(mode,H,W,b,target,lengths,key_column,protected,rule='convex',eps=4):
    # Stored FP64 embeddings are the problem data. A single reserved zero column
    # is required to eliminate any weight-addition rounding from the update.
    H,W,b,protected=map(np.asarray,(H,W,b,protected))
    need(all(x.dtype==np.float64 and np.all(np.isfinite(x)) for x in (H,W,b,protected)),'float64')
    need(H.ndim==2 and W.ndim==2 and protected.ndim==2 and protected.shape[0]>0 and
         W.shape[1]==H.shape[1]==protected.shape[1]==64 and b.shape==(W.shape[0],),'dimensions')
    need(type(key_column) is int and 0<=key_column<64,'column')
    need(np.all(W[:,key_column]==0) and np.all(protected[:,key_column]==0),'no exact null direction')
    need(np.max(np.abs(H))<=1 and np.max(np.abs(protected))<=1 and
         np.max(np.abs(W))<=1 and np.max(np.abs(b))<=2,'dot envelope')
    z=H@W.T+b
    key=H[:,key_column]
    delta,verdict=propose(mode,z,key,target,lengths,rule,eps)
    if verdict!='commit':return W.copy(),dict(status=verdict,delta=delta.tolist())
    cert=verify(mode,z,key,target,lengths,delta,rule,eps)
    child=W.copy()
    child[:,key_column]=delta/R
    # No partial write is returned if this deployment check fails.
    old=protected@W.T+b
    new=protected@child.T+b
    need(old.tobytes()==new.tobytes(),'protected FP64 replay')
    Z=np.rint(z*Q)
    committed=H@child.T+b
    need(np.all(np.abs((committed*Q-Z)-Q*key[:,None]*(delta/R))<eps),'unexpected dot error')
    return child,dict(status=verdict,delta=delta.tolist(),**cert)
