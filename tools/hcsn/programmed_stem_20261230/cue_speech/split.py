"""Waveform-only segmentation. No clock, model, expected count, source or class inputs."""
import numpy as np


def segments(pcm):
    """Silence-separated words in 8 kHz mono PCM16, as half-open sample offsets."""
    if (type(pcm) is not np.ndarray or pcm.dtype!=np.dtype('<i2') or pcm.ndim!=1
            or not 32<=len(pcm)<=48000):
        raise ValueError('expected a bounded 8 kHz mono waveform')
    z=np.pad(pcm.astype(np.float64),(0,-len(pcm)%32))
    power=np.mean(z.reshape(-1,32)**2,axis=1)
    # 4 ms cells. Estimate stationary background from low-energy blocks.
    k=len(power)//8
    floor=np.partition(power,k)[k]
    active=power>max(30.**2,4*floor)
    transitions=np.diff(np.r_[False,active,False].astype(np.int8))
    windows=[]
    for a,b in zip(np.flatnonzero(transitions==1),np.flatnonzero(transitions==-1)):
        # Merge short within-word stops. Never force a split at a scheduled time.
        if windows and a-windows[-1][1]<=19:
            windows[-1][1]=int(b)
        else:
            windows.append([int(a),int(b)])
    return [(max(0,(a-1)*32),min(len(pcm),(b+1)*32)) for a,b in windows if b-a>=6]
