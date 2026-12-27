"""Propagate shared latent directions through all output hypotheses."""
from geometry import *


class Family(NamedTuple):
    data:Geometry
    y:np.ndarray
    r:np.ndarray
    left:np.ndarray
    null:np.ndarray
    cap:np.ndarray


def transfer(lam,s,y,r,basis,query=None):
    # Interval centered at lam@y. The radius is additive + influence @ cap.
    g=uncertainty(lam,s,query)
    scale=1.+abs(lam)@(1.+abs(y))
    ops=abs(lam@s.H-basis)+1.e-12*scale[:,None]
    ops[:,:48]+=g
    base=abs(lam)@r+1.e-12*scale
    return lam@y,base*(1.+1.e-9),ops*(1.+1.e-9)


def reject_or_bound(s,y,r):
    A=np.linalg.pinv(s.H)
    n=np.linalg.qr(s.H,mode='complete')[0][:,-1]
    lam=np.vstack((A,n))
    basis=np.vstack((np.eye(49),np.zeros(49)))
    center,add,impact=transfer(lam,s,y,r,basis)
    lo=np.full(49,-4.);hi=-lo
    for _ in range(15):
        cap=np.maximum(abs(lo),abs(hi))
        radius=(add+impact@cap)*(1.+1.e-9)+1.e-12
        if abs(center[-1])>radius[-1]:return None
        lo=np.maximum(lo,center[:49]-radius[:49])
        hi=np.minimum(hi,center[:49]+radius[:49])
        if (lo>hi).any():return None
    return Family(s,y,r,A,n,np.maximum(abs(lo),abs(hi)))


def plausible(frames,obs):
    groups=[]
    for k,s in enumerate(frames):
        y,r=data(obs.y[k],obs.bits,k)
        r=r+1.e-11
        survivors=[]
        broad=(r+4.*s.radius().sum(1))*(1.+1.e-9)+1.e-12
        for j in exclude(s.H,y,broad):
            used=np.arange(len(y))!=j
            family=reject_or_bound(s.take(used),y[used],r[used])
            if family is not None:survivors.append(family)
        if not survivors:return None
        groups.append(survivors)
    return groups


def line(f,u):
    # Weighted median along the near-null output direction. It only selects
    # the dual witness. Its objective has no role in acceptance.
    row=f.null
    mask=abs(row)>1.e-15
    scales=f.r+f.data.radius()@f.cap[:48]
    freq=abs(row[mask])*scales[mask]
    roots=-u[:,mask]/row[mask][None,:]
    rank=np.argsort(roots,axis=1)
    pivot=(np.cumsum(freq[rank],axis=1)<.5*freq.sum()).sum(axis=1)
    idx=np.arange(len(u))
    return u+roots[idx,rank[idx,pivot],None]*row[None,:]


def scores(f,x):
    lam=line(f,x.H@f.left)
    center,add,impact=transfer(lam,f.data,f.y,f.r,x.H,x)
    width=(add+impact@f.cap)*(1.+1.e-9)+2.e-11
    return center-width,center+width


def conjunction(bases,x):
    rows=[]
    for block in bases:
        v=np.asarray([scores(f,x)for f in block])
        rows.append((np.min(v[:,0],axis=0),np.max(v[:,1],axis=0)))
    (bl,bh),(wl,wh),(rl,rh),(pl,ph)=rows
    tl,th=np.tanh(.5*bl),np.tanh(.5*bh)
    z=wl*0
    lo=np.stack([z,wl,rl-wh,pl-wh,-th,tl],axis=1)-1.e-10
    hi=np.stack([z,wh,rh-wl,ph-wl,-tl,th],axis=1)+1.e-10
    assert np.all(np.isfinite(lo))and np.all(np.isfinite(hi))and np.all(lo<=hi)
    return lo,hi


def proof(sensor,obs,t,coupled=True):
    frames=output_frames(sensor,obs)
    if not coupled:frames=[g.independent()for g in frames]
    bases=plausible(frames,obs)
    if not bases:return None
    lo=[];hi=[]
    for j in range(0,len(t.x),48):
        g=sensor.image(t.x[j:j+48])
        l,h=conjunction(bases,g if coupled else g.independent())
        lo.append(l);hi.append(h)
    lo=np.vstack(lo);hi=np.vstack(hi)
    stats=separation(t,lo,hi)
    return dict(points=stats,lo=lo,hi=hi,sizes=[len(b)for b in bases],
                max_cap=[max(float(np.max(f.cap))for f in b)for b in bases])


def audit(t,p,ref):
    # Check all six raw Q scores as an independent audit only.
    H=design(ref['network'],[t.x[:,:85]])[0]
    _,_,v,d=arrays(ref['network'])
    q=H[:,:48]@v.T+d
    b=np.tanh(.5*q[:,3])
    q=np.column_stack((b*0,q[:,:3],-b,b))
    assert np.all(p['lo']<=q) and np.all(q<=p['hi'])
    real=separation(t,q,q)
    assert np.all(p['points'][0]<=real[0])
    return real
