"""Deterministic six-word admission tests. A positive result only means 'may be recognized'."""
import numpy as np
HZ=16000
L=400
NFFT=512
BASE=np.hanning(L)
FREQ=np.arange(257)*HZ/NFFT
BARK=700*np.expm1(np.linspace(np.log1p(70/700.),np.log1p(7560/700.),26))
BANK=np.stack([np.maximum(0,np.minimum((FREQ-a)/(b-a),(c-FREQ)/(c-b))) for a,b,c in zip(BARK,BARK[1:],BARK[2:])])
BANK/=BANK.sum(axis=1,keepdims=True)
SIZES=(4,4,4,25,10,4)
ACTION=(0,1,3,4)


def mono(x,hz=16000):
    """Float input must already be in [-1,1]; signed PCM16 is converted."""
    x=np.asarray(x)
    if hz!=HZ or x.ndim!=1 or len(x)<6400 or len(x)>160000:
        raise ValueError('sampling')
    if x.dtype.kind=='i' and x.dtype.itemsize==2:
        return x.astype(float)/32768.
    if x.dtype.kind!='f' or not np.isfinite(x).all() or np.max(abs(x))>1.:
        raise ValueError('range')
    return x.astype(float)


def _features(x):
    # The file-free inference path duplicates the frozen analysis for standalone use.
    y=x-x.mean()
    y=y/(np.max(np.abs(y))+1.e-10)
    def frames(z):
        return np.lib.stride_tricks.sliding_window_view(np.pad(z,(L//2,L//2)),L)[::160]
    h=np.r_[y[0],y[1:]-.97*y[:-1]]
    power=abs(np.fft.rfft(frames(h)*BASE,n=NFFT,axis=1))**2
    mel=np.log(1.e-7+power@BANK.T)
    volume=np.log(np.mean(frames(y)**2,axis=1)+1.e-9)
    active=volume>volume.max()-5.
    m=mel-np.median(mel[active],axis=0)
    m-=m.mean(axis=1,keepdims=True)
    raw=mel-mel.mean(axis=1,keepdims=True)
    w=power/(1.e-15+power.sum(axis=1,keepdims=True))
    z=np.column_stack((.6*m+.4*raw,volume-np.median(volume[active]),
        np.mean(np.diff(np.signbit(frames(y))),axis=1)*12,4*(w@FREQ)/4000,
        np.log(1.e-6+w.max(1)),raw[:,:4].mean(1),raw[:,4:8].mean(1),raw[:,8:13].mean(1)))
    if not np.isfinite(z).all() or np.max(abs(z))>=63.9:raise ValueError('feature range')
    return np.rint(z*512.).astype('<i2')


def frame_report(f):
    """Acoustic shape and duration only. Cannot recover absolute input amplitude."""
    f=np.asarray(f)
    if f.ndim!=2 or f.shape[1]!=31 or f.dtype!=np.dtype('<i2') or not 41<=len(f)<=1001:
        raise ValueError('frames')
    x=f.astype(float)/512.
    level,cross,centroid,peak=x[:,24:28].T
    if np.any((cross<0)|(cross>12)|(centroid<0)|(centroid>8)|(peak>.001)):
        raise ValueError('feature domain')
    q10,q90=np.quantile(level,[.1,.9])
    active=level>q90-4.5
    v=active & (cross<2.7) & (centroid<2.9) & (peak>-3.75) & (peak<-.72)
    h=active & ((centroid>3.15)|(cross>3.1))
    c=centroid[active]
    delta=level[4:]-level[:-4]
    edge=(abs(delta)>1.)&(active[4:]|active[:-4])
    texture=np.sqrt(np.mean((x[6:,:24]-x[:-6,:24])**2,axis=1))
    jumps=(texture>.78)&active[6:]&active[:-6]
    # Reject stationary energy, narrow-band tones, band-limited rumble and broadband hiss.
    rules=dict(length=121<=len(f)<=501,energy=q90-q10>=1.75,
        active=active.sum()>=85 and active.mean()>=.28 and np.ptp(np.flatnonzero(active))>=99,
        voiced=v.sum()>=22 and v.sum()>=.16*active.sum(),
        high=h.sum()>=4 and h.sum()>=.028*active.sum(),
        movement=np.quantile(c,.9)-np.quantile(c,.1)>=.85 and edge.sum()>=12,
        texture=jumps.sum()>=15,tonal=np.mean(peak[active]>-.85)<.18)
    return {k:bool(a)for k,a in rules.items()}


def wave_report(x,hz=16000,f=None):
    """Additional checks need unnormalized PCM, unlike the frame-only gate."""
    y=mono(x,hz)
    if f is None:f=_features(y)
    if len(f)!=len(y)//160+1:raise ValueError('mismatched frames')
    out=frame_report(f)
    rms=float(np.sqrt(np.mean((y-y.mean())**2)))
    out.update(amplitude=1.e-4<=rms<=.58,dc=abs(y.mean())<.1,rail=float(np.mean(abs(y)>=.999))<.015)
    # 40 ms autocorrelation at a 20 ms hop. Take only frames near the 90th power percentile.
    a=np.lib.stride_tricks.sliding_window_view(y,640)[::320]
    a=a-a.mean(1,keepdims=True)
    u=np.mean(a*a,axis=1)
    a=a[u>max(1.e-9,.015*np.quantile(u,.9))]
    if len(a)<10:
        return dict(out,pitch=False,varied=False)
    lags=np.arange(40,229)
    corr=np.fft.irfft(abs(np.fft.rfft(a,n=2048,axis=1))**2,n=2048,axis=1)[:,lags]
    energy=np.column_stack((np.zeros(len(a)),np.cumsum(a*a,axis=1)))
    scale=np.sqrt(energy[:,640-lags]*np.maximum(0.,energy[:,-1:]-energy[:,lags]))
    corr/=scale+1.e-14
    k=corr.argmax(1)
    live=corr[np.arange(len(corr)),k]>=.49
    out['pitch']=bool(live.sum()>=9 and live.mean()>=.13)
    out['varied']=bool(live.sum()>1 and np.ptp(lags[k[live]])>=5)
    return out


def accept_frames(f):
    try:return all(frame_report(f).values())
    except (ValueError,TypeError,IndexError,OverflowError):return False


def accept_wave(x,hz=16000):
    try:return all(wave_report(x,hz).values())
    except (ValueError,TypeError,IndexError,OverflowError):return False


def agreement(y,z,*,full=False):
    """Compare two already decoded rows. Never treat common rejection as agreement."""
    rows=[np.asarray(a)for a in (y,z)]
    for a in rows:
        if a.shape!=(6,)or a.dtype.kind not in 'iu' or np.any(a<0)or np.any(a>=SIZES):return False
    return all(rows[0][i]==rows[1][i]for i in (range(6)if full else ACTION))


def allow_frames(f,y,z,*,full=False):
    return accept_frames(f) and agreement(y,z,full=full)


def allow_wave(x,y,z,hz=16000,*,full=False):
    return accept_wave(x,hz) and agreement(y,z,full=full)
