"""Reachable first-event probes. Stores both active logits as F32, not just a summary."""
import base64
import json
from pathlib import Path
import tempfile
import zlib
import numpy as np

if __package__:
    from .device import GPU,CPU,prepare,encode
    from .emit import HEADS,SIZES,basis,dig

TOL=1.e-4
OFFSETS=np.array([0.]+[sign*2.**(-k) for k in (23,21,19,17,15,12) for sign in (-1.,1.)],'<f4')


def cases(lanes,outcomes,fees):
    which=(np.arange(len(fees)),lanes)
    obs=np.zeros((len(fees),4),dtype='<f4')
    permit=obs.copy()
    charge=np.full_like(obs,.5)
    obs[which]=outcomes
    permit[which]=1.
    charge[which]=fees
    return encode(np.column_stack((obs,np.abs(obs),charge,permit))[:,None,:])


def active(size,params,backend,lanes,outcomes,fees):
    x=cases(lanes,outcomes,fees)
    def affine(x,name):
        return backend.linear(x,*params[name])
    h=affine(x,'input_projection')
    for j in range(SIZES[size][1]):
        k='blocks.'+str(j)+'.'
        z=backend.norm(h)
        value,_=backend.renewal(affine(z,k+'drive'),affine(z,k+'time'))
        mix=backend.join(value,affine(z,k+'gate'),0.)
        h=backend.join(h,affine(mix,k+'out'),SIZES[size][1]**-.5)
    results={name:affine(h,'heads.'+name)[np.arange(len(lanes)),0,lanes] for name in HEADS}
    if not all(np.isfinite(val).all() for val in results.values()):
        raise ArithmeticError('nonfinite score')
    return results


def summarize(data):
    if data.shape!=(156,7) or data.dtype!='<f4' or not np.isfinite(data).all():
        raise ValueError('margin file')
    lane,y,fee,ca,cv,ga,gv=data.T
    if not (np.array_equal(lane,np.repeat(np.arange(4),39))
            and np.array_equal(y,np.tile(np.repeat([-1,0,1],13),4))
            and np.array_equal(fee.reshape(12,13),
                  np.clip(fee.reshape(12,13)[:,:1]+OFFSETS,0.,1.))):
        raise ValueError('input order')
    flips=((ca>0)&(cv>0))!=((ga>0)&(gv>0))
    cp=(abs(ca)<=TOL)|(abs(cv)<=TOL)
    gp=(abs(ga)<=TOL)|(abs(gv)<=TOL)
    gap=np.maximum(abs(ca.astype(float)-ga),abs(cv.astype(float)-gv))
    if ((~cp|~gp)&flips&(gap<=TOL)).any():
        raise ArithmeticError('sign test')
    return dict(total=len(lane),flips=int(flips.sum()),cpu_defer=int(cp.sum()),
                gpu_defer=int(gp.sum()),any_defer=int((cp|gp).sum()),
                cpu_unflagged=int((flips&~cp).sum()),gpu_unflagged=int((flips&~gp).sum()),
                max_error=float(gap.max()),over=int((gap>TOL).sum()),sha256=dig(data))


def probe(record,code):
    size=record['size']
    params,facts=prepare(size,record,basis(SIZES[size][0]))
    lane=np.repeat(np.arange(4),3)
    y=np.tile([-1,0,1],4)
    price=np.full(12,.5,'<f4')
    for _ in range(2):
        price=np.clip(active(size,params,CPU(),lane,y,price)['PRED'],0.,1.)
    fee=np.clip(price[:,None]+OFFSETS,0.,1.).reshape(-1)
    lane,y=np.repeat(lane,13),np.repeat(y,13)
    a=active(size,params,CPU(),lane,y,fee)
    with tempfile.TemporaryDirectory() as tmp:
        g=GPU(Path(tmp),code)
        b=active(size,params,g,lane,y,fee)
        g.lib.finish()
    values=np.column_stack([lane,y,fee,a['ACT'],a['VERIFY'],b['ACT'],b['VERIFY']]).astype('<f4')
    raw=base64.b64encode(zlib.compress(values.tobytes(),9)).decode()
    return dict(size=size,facts=facts,summary=summarize(values),raw=raw)
