"""Time-varying harmonic source, turbulence and paired HCSN amplitude envelope."""
import numpy as np
from stem import recurrent


def trajectory(parts,cfg):
    rate=cfg['rate']
    lengths=[ms*rate//1000 for i,ms in parts]
    row=np.array([cfg['phones'][i] for i,ms in parts],float)
    target=np.repeat(row,lengths,axis=0)
    for i,b in enumerate(np.cumsum(lengths)[:-1]):
        w=min(rate*cfg['transition_ms']//1000,lengths[i]//2,lengths[i+1]//2)
        ramp=.5-.5*np.cos(np.pi*(np.arange(2*w)+.5)/(2*w))
        target[b-w:b+w]=row[i]+ramp[:,None]*(row[i+1]-row[i])
    return target


def envelope(target,cfg):
    stride=cfg['rate']*cfg['tick_ms']//1000
    levels=target.reshape(-1,stride,2).mean(1)
    drive=cfg['drive']*np.column_stack((levels,np.ones(len(levels))))
    states,_=recurrent(np.stack((drive,-drive)),backend='f64',dt=cfg['dt'])
    diff=(states[0]-states[1]).reshape(len(levels),3,3)
    mix=cfg['envelope_mix']
    gain=np.clip(diff[:,:,:2]/diff[:,:,2:],0,1)
    y=sum(w*gain[:,i] for i,w in enumerate(mix[1:]))
    stamps=np.arange(len(levels))*stride+(stride-1)/2
    return np.clip(target*mix[0]+np.column_stack([
        np.interp(np.arange(len(target)),stamps,v) for v in y.T]),0,1)


def voiced(clock,centers,cfg,scale=1.):
    t=np.arange(len(clock))/cfg['rate']
    b,a,f=cfg['pitch_hz']
    v,w=cfg['pitch_wobble_hz']
    freq=scale*(b+a*np.sin(np.pi*clock)+f*clock+v*np.sin(2*np.pi*w*t))
    phase=np.cumsum(2*np.pi*freq/cfg['rate'])
    k=np.arange(1,cfg['harmonics']+1)[None,:]
    hz=freq[:,None]*k
    lo,hi=cfg['harmonic_fade_hz']
    cutoff=.5+.5*np.cos(np.pi*np.clip((hz-lo)/(hi-lo),0,1))
    profile=np.full_like(hz,cfg['source_floor'])
    for peak,bw,weight in zip(centers.T,cfg['bandwidth_hz'],cfg['peak_gain']):
        profile+=weight/(1+((hz-peak[:,None])/(bw*.5))**2)
    amp=profile*cutoff/k**cfg['source_tilt']
    return (amp*np.sin(phase[:,None]*k)).sum(1)/np.sqrt(.5*(amp*amp).sum(1))


def turbulence(center,width,seed,rate):
    raw=np.random.default_rng(seed).standard_normal(len(center))
    grid=np.fft.rfftfreq(len(raw),1/rate)
    noise=np.fft.rfft(raw)
    anchors=np.arange(500,rate//2+1,250)
    shape=np.exp(-.5*((grid[None,:]-anchors[:,None])/210)**2)
    shape[:,0]=0
    waves=np.fft.irfft(shape*noise[None,:],n=len(raw),axis=1)
    gain=np.exp(-.5*((anchors[:,None]-center[None,:])/width[None,:])**2)
    mixed=(waves*gain).sum(0)
    return mixed/max(1e-12,np.sqrt(np.mean(mixed*mixed)))
