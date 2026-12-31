"""Separate prospective extension after seeing the first contradictory results."""
from pathlib import Path
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cases import BASE,enrollment
from cochlea import Enhanced
from acoustic import Hearing,VOCAB,need
from listen import PIN
from image import restore


def landscape(y):
    need(type(y) is np.ndarray and y.ndim==1 and y.dtype==np.dtype('<i2')
         and 480<=len(y)<=48000)
    x=y.astype('f8')
    x-=x.mean()
    win=np.hanning(256)
    frames=np.lib.stride_tricks.sliding_window_view(x,256)[::64]
    p=(frames**2).mean(1)
    need(p.max()>max(2.,3*np.quantile(p,.10)))
    if np.quantile(p,.10)<1.e-4*p.max():
        return 'lowFloor',y
    # A robust per-frame estimate for broad transient interference.
    z=np.pad(x,(256,256+(-len(x))%64))
    F=np.fft.rfft(np.lib.stride_tricks.sliding_window_view(z,256)[::64]*win)
    P=np.abs(F)**2
    band=P[:,3:-2]+1.e-6
    scale=np.quantile(band,.20,axis=1)/(-np.log(.8))
    flat=np.exp(np.log(band).mean(1))/band.mean(1)
    lo,hi=np.quantile(scale[4:-4],[.12,.88])
    if hi<=12*lo or (flat[4:-4]>.3).mean()<.10:
        return 'steady',y
    # Broadband spectral subtraction and overlap-add, no access to a clean channel.
    avg=.5*P+.25*np.vstack((P[0],P[:-1]))+.25*np.vstack((P[1:],P[-1]))
    gain=np.clip(1-2*scale[:,None]/(avg+1.e-6),.02,1)
    gain*=np.clip(1.5-2.8*flat[:,None],.08,1)
    cleaned=np.fft.irfft(F*gain)*win
    output=np.zeros_like(z)
    norm=np.zeros_like(z)
    for i,row in enumerate(cleaned):
        output[i*64:i*64+256]+=row
        norm[i*64:i*64+256]+=win**2
    signal=output[256:256+len(x)]/norm[256:256+len(x)]
    return 'changing',np.rint(signal).clip(-32768,32767).astype('<i2')


class Routing:
    def __init__(self,image):
        _,w,l=restore(image)
        self.v1=Hearing.load(w,l,(BASE/'ENROLLED.json').read_bytes(),PIN)
        self.v2=Enhanced(enrollment())

    def hear(self,wave):
        try:
            route,y=landscape(wave)
        except ValueError:
            return dict(status='unknown',words=[],authority='DENY_ALL',external_actions=0)
        return (self.v1 if route=='lowFloor' else self.v2).hear(y)
