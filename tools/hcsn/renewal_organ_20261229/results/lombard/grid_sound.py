"""Signal-only frontend for a segmented color token. Rates and temporal coordinates are explicit."""
import numpy as np

TICKS=12
HZ=16000
NFFT=512
L=400
BASE=np.hanning(L)
BARK=700*np.expm1(np.linspace(np.log1p(70/700.),np.log1p(7560/700.),26))
FREQ=np.arange(257)*HZ/NFFT
def filterbank():
    bands=[]
    for a,b,c in zip(BARK,BARK[1:],BARK[2:]):
        u=np.maximum(0,np.minimum((FREQ-a)/(b-a),(c-FREQ)/(c-b)))
        bands.append(u/u.sum())
    return np.array(bands)
BANDS=filterbank()

def targets(a,b):
    return a+(b-a)*(np.arange(TICKS)+.5)/TICKS
def sample(f,clock,a,b):
    t=targets(a,b)
    z=np.vstack([np.interp(t,clock,row)for row in f.T]).T
    return z
def sound(x,a,b):
    """12 x 32. Remove volume and local spectral tilt. Columns have no semantic metadata."""
    assert x.ndim==1 and 0<=a<b<=len(x)/HZ+1e-6 and np.isfinite(x).all()
    y=x.astype(float)-np.mean(x)
    y=y/(np.max(np.abs(y))+1e-10)
    h=np.r_[y[0],y[1:]-.97*y[:-1]]
    def frame(z):
        return np.lib.stride_tricks.sliding_window_view(np.pad(z,(L//2,L//2)),L)[::128]
    f=frame(h)
    power=abs(np.fft.rfft(f*BASE,n=NFFT,axis=1))**2
    mel=np.log(1e-7+power@BANDS.T)
    volume=np.log(np.mean(frame(y)**2,axis=1)+1e-9)
    active=volume>volume.max()-5.
    # Robust whole-utterance channel correction. No waveform from another recording enters.
    avg=np.median(mel[active],axis=0)
    m=mel-avg
    m=m-m.mean(axis=1,keepdims=True)
    raw=mel-mel.mean(axis=1,keepdims=True)
    spec=.6*m+.4*raw
    w=power/(1e-15+power.sum(axis=1,keepdims=True))
    extra=np.column_stack((volume-np.median(volume[active]),
        np.mean(np.diff(np.signbit(frame(y))),axis=1)*12,
        4*(w@FREQ)/4000,
        np.log(1.e-6+w.max(1)),
        raw[:,:4].mean(1),raw[:,4:8].mean(1),raw[:,8:13].mean(1),raw[:,13:18].mean(1)))
    data=np.column_stack((spec,extra))
    clock=np.arange(len(f))*128/HZ
    z=sample(data,clock,a,b)
    assert z.shape==(TICKS,32)and np.isfinite(z).all()
    return z.astype('<f4')
def duration(a,b):
    return np.float32(b-a)
