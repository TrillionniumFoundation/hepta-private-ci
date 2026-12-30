"""A ten-way acoustic *probe* for already-isolated Mandarin digits.

No speech generator, voice templates or label hints are imported. A reader
designed by the same investigator on development waveforms is not a blinded
listener or a Mandarin ASR. Its only input is mono 16 kHz signed PCM.
"""
import numpy as np
UNKNOWN=10

def classify(pcm):
    x=np.asarray(pcm)
    if x.ndim!=1 or x.dtype!=np.dtype('<i2') or not 1600<=len(x)<=24000:return UNKNOWN
    w=np.lib.stride_tricks.sliding_window_view(x.astype(float),480)[::80]
    w=w-w.mean(axis=1,keepdims=True)
    e=abs(np.fft.rfft(w*np.hanning(w.shape[1]),1024,axis=1))**2
    f=np.fft.rfftfreq(1024,1/16000)
    bands=(0,530,930,1660,2090,3040,8100)
    q=np.stack([e[:,(a<=f)&(f<b)].sum(axis=1)for a,b in zip(bands,bands[1:])]).T
    rms=np.sqrt(q.sum(axis=1))
    support=np.flatnonzero(rms>.035*max(rms))
    if len(support)<20 or abs(x.astype(float)).max()<500:return UNKNOWN
    active=np.arange(support[0],support[-1]+1)
    if len(active)>135 or len(support)<.75*len(active):return UNKNOWN
    # Require sufficient periodic energy, never infer from just silence or air.
    lag=np.fft.irfft(abs(np.fft.rfft(w,1024,axis=1))**2,1024,axis=1)
    cycles=lag[:,50:231].max(axis=1)>.35*lag[:,0]
    if (cycles & (rms>.12*max(rms))).sum()<12:return UNKNOWN
    p=np.stack([q[z].sum(axis=0)for z in np.array_split(active,6)])
    p/=p.sum(axis=1,keepdims=True)+1.e-10
    low,mid,central,front,bright,high=p.T
    vowel=p[2:4].mean(axis=0);tail=p[-2:].mean(axis=0)
    friction=high[0]>.45
    opening=vowel[1]+vowel[2]
    # Open /a/: onset sibilance or terminal nasal distinguishes san from ba.
    if opening>.48:
        if friction or low[-1]>.70:return 3
        # Rhotic vowel: lower F1, energy in the first band persists.
        if low[2:4].mean()>.13:return 2
        return 8
    if vowel[0]<.38:return UNKNOWN
    # Stable high front vowel, with or without an aspirated affricate.
    if tail[4]+tail[5]>.12 and tail[2]<.10:return 7 if friction else 1
    # Nasal coda and preceding front vowel.
    if low[-1]>.93 and (front+bright)[1:4].max()>.055:return 0
    # Apical vowel after /s/, versus /iou/ after a short affricate.
    if friction and tail[2]>.065 and tail[1]<.16:return 4
    if high[0]>.20 or friction:return 9
    # Rounded steady /u/ versus a front-to-back glide.
    if (front+bright)[0:4].max()<.027 and mid[2:5].max()<.22:return 5
    if tail[1]>.075 or tail[2]>.045:return 6
    return UNKNOWN