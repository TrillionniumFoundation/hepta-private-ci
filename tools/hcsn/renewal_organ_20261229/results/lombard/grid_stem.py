"""Vector evaluation of the pinned two-layer leased stem, with read-only temporal features.
Source for affine_coefficients: tools/hcsn/leased_stem_20261230/model.py in hepta-private-ci.
No session data, speaker id, text, inferred class, or target is a stem input.
"""
from pathlib import Path
import io,hashlib,json
import numpy as np
ARTIFACT='hepta_hcsn_leased_stem_v1.npz'
IDENTITY='a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e'
def load_core(p):
    raw=Path(p).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=IDENTITY:raise ValueError('wrong stem')
    with np.load(io.BytesIO(raw),allow_pickle=False)as z:
        assert json.loads(bytes(z['metadata']))['identity']=='e83a67a5ec847e38e0595704aff7414819d22361c7f9149effc23916045c0173'
        return {n:z[n].astype(float)for n in z.files if n!='metadata'}

def affine_coefficients(drive, time, dt_min, dt_max):
    """Current upstream triangular flow, with stable slow-decay integral."""
    dt = dt_min + (dt_max - dt_min) / (1 + np.exp(-np.clip(time, -700, 700)))
    distance = .825 - drive
    y = np.maximum(distance, 0.)
    z, gap = np.exp(-y), -np.expm1(-y)
    call = gap * gap * ((469/2474)*(2+z) + (2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*np.exp(-4*y)-gap)
    call = np.clip(call, 0., 1.)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(distance >= 0, (.625+.5*y)*z*z,
                   1-.375*np.exp(2*np.minimum(distance, 0.)))
    lam, eq = .5+hit, .5/(.5+hit)
    steady = (3*call+9*put+4*eq*hit)/16
    db, da = np.exp(-.75*dt), np.exp(-lam*dt)
    absolute = np.abs(lam-.75)*dt
    ratio = np.divide(-np.expm1(-absolute), absolute,
                      out=np.ones_like(absolute), where=absolute != 0)
    g = .75*.25*hit*dt*np.exp(-np.minimum(lam, .75)*dt)*ratio
    return dict(db=db, g=g, rb=-np.expm1(-.75*dt)*steady-g*eq,
                da=da, ra=-np.expm1(-lam*dt)*eq, dt=dt,
                call=call, put=put, hit=hit)



def run(core,x,elapsed,*,clear=False,trace=None):
    n,t,d=x.shape
    if not (d==32 and elapsed.shape==(n,t) and np.all(x[:,:,0]==0)and
        np.isfinite(x).all()and np.max(abs(x))<=1. and
        np.isfinite(elapsed).all()and elapsed.min()>=0 and elapsed.max()<=1.e6):raise ValueError('numeric port')
    b=np.full((n,2,64),.5);a=b.copy()
    mem=np.full((n,4,len(core['rates'])),.5)
    seq=[]
    def dense(k,v):return v@core[k+'.weight'].T+core[k+'.bias']
    for j in range(t):
        if clear:b.fill(.5);a.fill(.5);mem.fill(.5)
        h=dense('input_projection',x[:,j])
        for i in range(2):
            u=h/np.sqrt(1.e-6+np.mean(h*h,axis=1,keepdims=True))
            p='blocks.%d.'%i
            q=affine_coefficients(dense(p+'drive',u),dense(p+'time',u),.05,1.)
            b[:,i]=q['db']*b[:,i]+q['g']*a[:,i]+q['rb']
            a[:,i]=q['da']*a[:,i]+q['ra']
            mix=6*(b[:,i]-.375)/(1+np.exp(-np.clip(dense(p+'gate',u),-700,700)))
            h=h+2**-.5*dense(p+'out',mix)
        z=-elapsed[:,j,None]*core['rates']
        mem=np.exp(z)[:,None]*mem-np.expm1(z)[:,None]*b[:,1,:4,None]
        if trace is not None:trace.append((b.copy(),a.copy(),mem.copy(),h.copy()))
        # The receipt input is always missing. Only hidden and four physical-time memory taps.
        seq.append(np.column_stack((h,2*(mem@core['memory_weights']-.5))))
    v=np.stack(seq,axis=1)
    if not np.isfinite(v).all():raise ValueError('nonfinite')
    return v

def front(x,mean,scale):
    # No semantic bit, duration label or class channel on port 0.
    if x.shape[-1]!=31 or np.any(scale<=0):raise ValueError('31 lanes')
    u=np.tanh((x.astype(float)-mean)/scale)
    return np.concatenate((np.zeros_like(u[:,:,:1]),u),axis=-1)
def calibration(x):
    return np.stack((x.mean(axis=(0,1),dtype=float),np.maximum(1.e-4,2.*x.std(axis=(0,1),dtype=float)))).astype('<f4')
def ticks(core,raw,norm,dt,clear=False):
    t=raw.shape[1]
    x=front(raw,*norm)
    out=run(core,x,np.broadcast_to(dt[:,None]/t,(len(dt),t)),clear=clear)
    return out
