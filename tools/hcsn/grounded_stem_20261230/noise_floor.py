"""Offline two-token development diagnostic. Mono, 16000 Hz, s16le.
No identity, transform, version or reference labels enter the decoder.
"""
import numpy as np
if __package__:
    from . import noise_read as nr
else:
    import noise_read as nr

HEADS=("baseline","quorum","crop","wiener","both")
PRIMARY="wiener"


def _waveform(x):
    return np.clip(np.rint(x),-32768,32767).astype("<i2").tobytes()


def _channel(pcm):
    # Spectrum of a stationary background from the lowest-energy sixth of frames.
    x=np.frombuffer(pcm,dtype="<i2").astype(float)
    if len(x)<1600:
        return None
    x-=np.median(x)
    N,H=400,80
    w=np.hanning(N)**.5
    frames=np.lib.stride_tricks.sliding_window_view(x,N)[::H]
    e=np.mean(frames**2,axis=1)
    quiet=np.argsort(e)[:max(3,len(e)//6)]
    q=float(e[quiet].mean())
    # A background estimate near the quantisation floor cannot justify an override.
    if q<9 or e.max()<20*q:
        return None
    active=np.flatnonzero(e>max(5*q,.006*e.max()))
    if active.size<5:
        return None
    a=max(0,int(active[0])*H)
    b=min(len(x),int(active[-1])*H+N)
    # Reuse identical endpoints for the crop-only ablation.
    crop=_waveform(x[a:b])
    f=np.fft.rfft(frames*w,n=512)
    p=abs(f)**2
    floor=p[quiet].mean(axis=0)
    # Shrink the per-bin power estimate towards the mean for short clips.
    v=.70*floor+.30*q*np.sum(w*w)+1e-12
    sm=np.pad(p,((1,1),(1,1)),mode="edge")
    smooth=(sm[:-2,1:-1]+sm[2:,1:-1]+sm[1:-1,:-2]+sm[1:-1,2:]+4*p)/8
    # Positive-part Wiener gain at the original phase with a small residual floor.
    gain=np.maximum(.02,1-1.5*v/(smooth+1e-12))
    signal=np.fft.irfft(f*gain,512)[:,:N]*w
    y=np.zeros_like(x)
    norm=np.zeros_like(x)
    for j,s in enumerate(signal):
        y[j*H:j*H+N]+=s
        norm[j*H:j*H+N]+=w*w
    y/=np.maximum(.25,norm)
    return crop,_waveform(y[a:b])


def attempts(pcm):
    prior=nr.attempts(pcm)
    b,l=prior["baseline"],prior["loose"]
    trusted=b if (b=="4" or b==l=="1") else "?"
    out=dict.fromkeys(HEADS,trusted)
    out["baseline"]=b
    if b!="?" or l!="1":
        return out
    z=_channel(pcm)
    if z is None:
        return out
    for key,obs in zip(("crop","wiener"),z,strict=True):
        out[key]="1" if nr._original(obs)=="1" else "?"
    out["both"]="1" if out["crop"]==out["wiener"]=="1" else "?"
    return out


def symbol(pcm):
    return attempts(pcm)[PRIMARY]
