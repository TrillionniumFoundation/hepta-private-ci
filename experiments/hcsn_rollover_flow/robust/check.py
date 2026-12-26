"""Run with python -m robust.check. Radian units, dimensionless model time."""
import json
import numpy as np
from .radial import B,NOISE,field,encode,receive


def forcing(t,y):
    # Cases are stacked along the leading axis.
    e=y/np.maximum(1.e-9,np.linalg.norm(y,axis=-1,keepdims=True))
    j=np.stack([-e[...,1],e[...,0]],axis=-1)
    w=np.zeros_like(y)
    w[1]=e[1]
    w[2]=-e[2]
    w[3]=j[3]
    w[4]=-j[4]
    w[5]=[np.cos(13*t),np.sin(13*t)]
    w[6]=[1. if int(t*3)%2 else -1.,0.]
    return NOISE*w


def run(dt,mode="hx"):
    radii=np.array([0.,.009,.018,.05,.07,.09])
    phase=2*np.pi*np.arange(8)/8
    y=radii[:,None,None]*np.stack([np.cos(phase),np.sin(phase)],axis=-1)
    y=np.broadcast_to(y,(7,*y.shape)).copy()
    def f(t,u):
        return field(u,forcing(t,u),mode)
    history=[y.copy()]
    for i in range(round(8/dt)):
        t=i*dt
        a=f(t,y)
        b=f(t+.5*dt,y+.5*dt*a)
        c=f(t+.5*dt,y+.5*dt*b)
        d=f(t+dt,y+dt*c)
        y=y+(dt/6)*(a+2*b+2*c+d)
        history.append(y.copy())
    z=np.stack(history)
    r=np.linalg.norm(z,axis=-1)
    high=r[round(.75/dt):,:,3:]
    low=r[round(4/dt):,:,:3]
    x=B+z[round(.75/dt):,:,3:,:,0]
    crossings=np.sum(x[1:]*x[:-1]<0,axis=0)
    out=dict(mode=mode,dt=dt,n_trajectories=int(np.prod(y.shape[:-1])),
             low_max_radius=float(low.max()),high_min_radius=float(high.min()),
             high_max_radius=float(high.max()),high_fewest_crossings=int(crossings.min()),
             high_most_crossings=int(crossings.max()))
    # Worst independent read perturbations for a squared signal.
    signals=encode(z)
    lo_max,hi_min=0.,1.
    rms=1.
    for gap in [1.47,1.57,1.67]:
        step=round(gap/dt)
        left=slice(round(4/dt),-step)
        right=slice(round(4/dt)+step,None)
        l,r=z[left,...,0],z[right,...,0]
        rms=min(rms,float(np.sqrt(.5*(l[:,:,3:]**2+r[:,:,3:]**2)).min()))
        lo=receive(signals[left],signals[right],.01*np.where(l<0,-1.,1.),.01*np.where(r<0,-1.,1.))
        hi=receive(signals[left],signals[right],-np.clip(l,-.01,.01),-np.clip(r,-.01,.01))
        lo_max=max(lo_max,float(lo[:,:,:3].max()))
        hi_min=min(hi_min,float(hi[:,:,3:].min()))
    out.update(high_min_rms=rms,low_max_kick=lo_max,high_min_kick=hi_min)
    if mode in ("hx","constant","no_call","no_risk"):
        assert low.max()<.0004 and high.min()>.119 and high.max()<.121
        assert lo_max<.018 and hi_min>.05 and rms>.059
        assert crossings.min()>=1
    return out


if __name__=="__main__":
    print(json.dumps([run(.005,m) for m in ["hx","constant","no_call","no_risk","no_rotation","no_radial"]]
                     +[run(.0025)],indent=2,allow_nan=False))
