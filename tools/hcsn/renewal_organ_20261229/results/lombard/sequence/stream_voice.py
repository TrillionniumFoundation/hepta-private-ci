"""Class-independent clock verifier. No import from synthesis modules."""
import numpy as np

# Public voice timing contract: (samples, base pitch, phase at closure).
CLOCKS=((6400,126.,.659),(5840,174.,.695),(6960,100.,.625),(6240,146.,.718))
RATE=16000
def closures(clock,n):
    """Expected glottal closure events only, no waveform or spectral template."""
    samples,pitch,close=clock
    ticks=samples//80
    t=(np.arange(ticks)+.5)/ticks
    f=pitch*(1.022+.133*np.sin(np.pi*t)-.248*t+.006*np.sin(41*t)+.003*np.sin(107*t))
    for k in range(1,ticks):f[k]=.69*f[k-1]+.31*f[k]
    # Integrate the public F0 through the half-window of lead before the clip.
    hz=np.interp(np.arange(n+1),np.arange(ticks)*80,f)
    phase=.16+(512*f[0]+np.r_[0,np.cumsum((hz[:-1]+hz[1:])*.5)])/RATE
    events=np.arange(np.ceil(phase[0]-close),phase[-1]-close)+close
    where=np.interp(events,phase,np.arange(n+1))
    j=where.astype(int);d=where-j
    return (np.bincount(j,1-d,minlength=n+2)+np.bincount(j+1,d,minlength=n+2))[:n]

def phases(x,clock):
    # At a glottal closure the negative pressure slope returns abruptly to zero.
    # The quadrature phase (+i) of the pressure is used for this edge test.
    y=closures(clock,len(x))
    scores=[]
    for k in range(8):
        j=(k*len(x))//8;end=((k+1)*len(x))//8
        win=np.hanning(end-j)
        f=np.fft.rfftfreq(len(win),1/RATE)
        hz=(f>=100)&(f<=3800)
        expected=np.fft.rfft(y[j:end]*win)[hz]
        z=1j*np.fft.rfft(x[j:end]*win)[hz]
        unit=z/np.maximum(1e-14,abs(z))
        score=np.vdot(expected,unit).real/max(1e-12,np.linalg.norm(expected)/np.sqrt(2))
        scores.append(float(score))
    return np.asarray(scores)

def repeated(x):
    n=len(x);width=round(.05*n)
    clips=[]
    for k in range(8):
        j=round(n*(k+.5)/8-width/2)
        z=x[j:j+width];z=z-z.mean()
        clips.append(z/max(1.e-12,np.linalg.norm(z)))
    a=np.asarray(clips)
    return bool(np.max(np.triu(a@a.T,2))>.995)

def observe(data,linear):
    x=np.asarray(data,dtype=float).ravel()
    if len(x)<400 or len(x)>32000 or not np.isfinite(x).all() or np.ptp(x)<1.e-9:
        return dict(linear=-1,bounds=-1,weak=-1,strict=-1,reason='signal')
    code=linear(x)
    nearest=min(CLOCKS,key=lambda k:abs(len(x)-k[0]))
    e=x@x;m=int(.15*len(x))
    valid=(abs(len(x)/nearest[0]-1)<=.03 and min(x[:m]@x[:m],x[-m:]@x[-m:])>=e*1.e-5)
    if not valid:return dict(linear=code,bounds=-1,weak=-1,strict=-1,reason='bounds')
    z=phases(x,nearest)
    weak=bool(z.mean()>=1.5)
    if not weak:reason='phase_mean'
    elif (z>0).sum()<6:reason='phase_count'
    elif np.any((z[1:6]<.5)&(z[2:7]<.5)):reason='local'
    elif repeated(x):reason='repeat'
    else:reason='ok'
    return dict(linear=code,bounds=code,weak=code if weak else -1,
                strict=code if reason=='ok'else -1,reason=reason,z=z)

def mutate(x,kind):
    """Deterministic perturbations for the precommitted panel, outside the observer."""
    n=len(x);s=x.copy();e=n//8
    if kind=='clean':return s
    if kind=='reverse':return s[::-1].copy()
    if kind in ('far','near','short'):
        a,b,w={'far':(2*e,5*e,e),'near':(3*e,4*e,e),'short':(4*e-160,4*e,160)}[kind]
        s[a:a+w]=x[b:b+w];s[b:b+w]=x[a:a+w]
        return s
    if kind=='cut':return x[:6*e]
    if kind=='padcut':s[6*e:]=0;return s
    if kind=='cut10':return x[:-160]
    if kind=='repeat_half':s[4*e:]=x[:4*e];return s
    if kind=='repeat_local':s[5*e:6*e]=x[2*e:3*e];return s
    if kind=='advance':return np.r_[x[1280:],np.zeros(1280,dtype=x.dtype)]
    if kind=='delay':return np.r_[np.zeros(1280,dtype=x.dtype),x[:-1280]]
    if kind.startswith('duration_'):
        q=int(kind[9:])/100
        return np.rint(np.interp(np.linspace(0,n-1,round(q*n)),np.arange(n),x)).astype('<i2')
    if kind=='mute':return np.zeros_like(x)
    if kind=='gain':return np.rint(x*.55).astype('<i2')
    if kind.startswith('noise_'):
        db,seed=map(int,kind[6:].split('_'))
        noise=np.random.default_rng(seed).standard_normal(n)
        y=noise*(np.linalg.norm(x.astype(float))/np.linalg.norm(noise)*10**(-db/20))
        return np.clip(np.rint(x+y),-32768,32767).astype('<i2')
    raise ValueError('unknown condition')
