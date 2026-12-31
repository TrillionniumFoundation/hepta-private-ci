"""Frame analysis and hand-authored drives. No corpus, class order or speaker state."""
from pathlib import Path
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_spoken'))
from waveform import need,pcm,from_wave,pin
sys.path.insert(0,str(HERE.parent))
import stem

def unit(x):
    return x/np.maximum(1.e-12,np.linalg.norm(x,axis=-1,keepdims=True))

def filters(s):
    freq=np.arange(129)[:,None]*8000/256
    u=700*np.expm1(np.linspace(np.log1p(30./700),np.log1p(3775./700),34))*s
    w=np.maximum(0,np.minimum((freq-u[:-2])/(u[1:-1]-u[:-2]),(u[2:]-freq)/(u[2:]-u[1:-1])))
    return w/np.maximum(1.,w.sum(0))

COS=np.cos((np.arange(32)[:,None]+.5)*np.arange(1,16)*np.pi/32)*.25
HANN=np.hanning(200)
SCALES=(.86,.93,1.,1.07,1.14)
BANK=np.stack([filters(s) for s in SCALES])


def analyse(w):
    x=w.astype('f8')/32768
    x-=x.mean()
    x=np.pad(x,(0,(-(len(x)-200))%80))
    def frames(u):return np.lib.stride_tricks.sliding_window_view(u,200)[::80]
    e=(frames(x)**2).mean(1)
    x[1:]-=.96*x[:-1].copy()
    a=np.abs(np.fft.rfft(frames(x)*HANN,256))**2
    p=a@BANK
    return e,p


def warp(seq,n,clock):
    # Integrate the frame histogram against equal bins in a warped time axis.
    t=np.r_[0,np.cumsum(clock)]
    edge=np.linspace(0,t[-1],n+1)[:,None]
    overlap=np.maximum(0,np.minimum(t[1:],edge[1:])-np.maximum(t[:-1],edge[:-1]))
    return (overlap/overlap.sum(1,keepdims=True))@seq


def drive(spec,n=8,g=.5,f=.8,norm=.65,lifter=0.,compress=0.,anchor=0.,dct=True):
    e,p=spec
    floor=np.percentile(e,8)
    peak=e.max()
    need(peak>1.e-10)
    high=max(min(3*floor,.08*peak),.0008*peak)
    active=np.flatnonzero(e>high)
    region=slice(max(0,active[0]-2),active[-1]+3)
    power=e[region]/peak
    loge=np.log(np.maximum(1.e-5,power))
    level=p.sum(2).mean(0)
    a=np.maximum(p-f*np.percentile(p,8,axis=1,keepdims=True),0)[:,region]
    z=np.maximum(a/np.maximum(1.e-10,a.max((1,2),keepdims=True)),1.e-5)
    u=np.log(z) if compress==0 else np.expm1(np.log(z)*compress)/compress
    if dct:
        h=u@COS
        gain=(1.+np.arange(15))**lifter
        gain/=np.sqrt(np.mean(gain**2))
        h=h*gain
    else:
        h=u.reshape(len(u),len(power),16,2).mean(3)
        h=(h-h.mean(2,keepdims=True))[:,:,:15]
    h=np.concatenate((h/10,np.broadcast_to(.5+loge/10,h.shape[:2])[:,:,None]),2)
    h-=norm*h.mean(1,keepdims=True)
    a=np.maximum(.0001,level[region]/max(1.e-10,level.max()))
    mix=np.clip(.5+loge/12,0.,1.)
    voiced=.15+mix+np.clip(.5+np.log(a)/12,0.,1.)
    clock=voiced**g
    if anchor:
        clock*=1+anchor*np.r_[0,np.linalg.norm(np.diff(h[2],axis=0),axis=1)]
    return warp(h,n,clock).clip(-1.65,1.65)


def expose(seq,state='pair',dt=2.,strength=.6):
    limit=12 if state=='reset' else 96
    if len(seq)>limit:
        return np.concatenate([expose(seq[j:j+limit],state,dt,strength) for j in range(0,len(seq),limit)])
    shape=seq.shape
    q=seq.reshape(-1,*shape[-2:])
    if state=='plain':
        return q.reshape(*shape)
    u=strength*np.concatenate([q,-q])
    if state=='reset':
        u=u.reshape(-1,1,shape[-1])
    z,_=stem.recurrent(u,dt=dt)
    a,b=np.split(z.reshape(2*len(q),shape[-2],-1),2)
    boundary,ready,theta=np.split(a-b,3,axis=2)
    if state!='reset':
        boundary[:,1:]-=np.exp(-.75*dt)*boundary[:,:-1].copy()
    return np.stack([boundary,ready,theta],axis=-1).reshape(*shape,3)


def vectors(z,span=1,mix=(1.,0.,.25)):
    if z.ndim==5:
        z=z@np.asarray(mix)
    z=z[:,2-span:3+span]
    u=unit(z.reshape(*z.shape[:2],-1))
    return unit(u.mean(1))
