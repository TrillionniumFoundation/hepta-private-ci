"""Whole-utterance acoustics. No boundaries, identities or transcriptions in this module."""
import numpy as np
from grid_sound import L,NFFT,HZ,BASE,FREQ,BANDS
HOP=160
def analysis(x):
    if x.ndim!=1 or not np.isfinite(x).all()or not 6400<=len(x)<=160000:raise ValueError('wave')
    y=x.astype(float)-np.mean(x)
    y=y/(np.max(np.abs(y))+1e-10)
    h=np.r_[y[0],y[1:]-.97*y[:-1]]
    def frame(z):
        return np.lib.stride_tricks.sliding_window_view(np.pad(z,(L//2,L//2)),L)[::HOP]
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
    z=data[:,:31]
    # Signed Q9 storage. Order and frame count come entirely from the waveform.
    if not np.isfinite(z).all()or np.max(abs(z))>=63.9:raise ValueError('feature range')
    return np.rint(z*512.).astype('<i2')
def encoded(z):return z.astype(float)/512.
