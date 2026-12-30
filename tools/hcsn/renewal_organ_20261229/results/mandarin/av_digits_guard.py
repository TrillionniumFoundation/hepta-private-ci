"""Independent waveform-only rejection experiment, always offline.
No ASR, TTS, reference waveforms, label or style metadata enter this module.
"""
import numpy as np
from av_cmn_rule import classify
Q,S=1<<24,1<<38
TONES=(2,1,4,1,4,3,4,1,1,3)
# Same waveform meter as av_patch_cmn.py, copied to avoid importing a TTS.
def pitch(x,fs):
    # Waveform-only autocorrelation pitch probe independent of synthesis.
    x=np.asarray(x,dtype=float)
    size=int(.046*fs);hop=int(.006*fs)
    frames=np.lib.stride_tricks.sliding_window_view(x,size)[::hop].copy()
    frames-=frames.mean(axis=1,keepdims=True)
    rms=np.sqrt((frames**2).mean(axis=1))
    low,high=int(fs/320),int(fs/65)
    length=1<<(2*size-1).bit_length()
    corr=np.fft.irfft(abs(np.fft.rfft(frames,length,axis=1))**2,n=length,axis=1)
    peaks=low+np.argmax(corr[:,low:high],axis=1)
    voiced=(rms>.16*max(rms))&(corr[np.arange(len(peaks)),peaks]>.35*corr[:,0])
    if voiced.sum()<8:return 0
    hz=fs/peaks[voiced]
    with np.errstate(invalid='ignore'):
        z=np.array([np.median(v) for v in np.array_split(hz,5)])
    z/=np.median(z)
    if z[0]-z[-1]>.18:return 4
    if z[0]-z[2]>.08 and z[-1]-z[2]>.12:return 3
    if z[-1]-z[0]>.14:return 2
    return 1


def carry(engine,x):
    # Six 5 ms band envelopes, smoothed by HIA. No floating recurrence.
    prev=x[0].tolist();state=(0,)*20;z=[]
    k=round(.55*S)
    rows=tuple((j,6+j,S-k,k,0)for j in range(6))+((0,0,0,0,0),)*14
    for y in x:
        v=y.tolist()
        old=state
        result,state=engine.step(v+prev+[0]*20,rows,state)
        for j in range(6):
            if (result[j],state[j])!=divmod((S-k)*v[j]+k*prev[j]+old[j],S):
                raise ArithmeticError('control identity')
        prev=list(result[:6]);z.append(prev)
    return np.asarray(z)/Q

def guard(engine,x):
    """Return baseline, baseline plus tone, acoustic shape, shape plus tone."""
    d=classify(x)
    if d==10:return (10,10,10,10)
    t=d if pitch(x,16000)==TONES[d] else 10
    fail=(d,t,10,10)
    w=np.lib.stride_tricks.sliding_window_view(x.astype(float),480)[::80]
    w=w-w.mean(axis=1,keepdims=True)
    e=abs(np.fft.rfft(w*np.hanning(480),1024,axis=1))**2
    f=np.fft.rfftfreq(1024,1/16000)
    edges=(0,530,930,1660,2090,3040,8100)
    bands=np.stack([e[:,(a<=f)&(f<b)].sum(axis=1)for a,b in zip(edges,edges[1:])]).T
    power=bands.sum(axis=1)
    a=np.flatnonzero(power>.035**2*power.max())
    if not 24<=a[-1]-a[0]+1<=108 or np.max(np.diff(a))>7:return fail
    # A single near-pure line is insufficient even when the meter shows voicing.
    energy=e.sum(axis=0)
    f0=f[np.argmax(energy)]
    if energy[abs(f-f0)>75].sum()<.035*energy.sum():return fail
    v=bands[a[0]:a[-1]+1]
    q=np.rint(v/power.max()*Q).astype(np.int64)
    if q.min()<0 or q.max()>Q:raise ArithmeticError('range')
    s=carry(engine,q)
    p=np.stack([z.sum(axis=0)for z in np.array_split(s,6)])
    p/=p.sum(axis=1,keepdims=True)+1.e-15
    l,m,c,r,b,h=p.T
    close=l[2:4].mean()
    frontal=r+b
    rise=frontal[1:4].max()
    last=frontal[-2:].mean()
    openv=(m+c)[2:4].mean()
    # Necessary acoustic cues. Each row may abstain even in-domain.
    choices=(
      h[0]<.18 and rise>.060 and l[-1]>.90 and l[-2]>.73 and (m+c)[-1]<.11, # ling
      h[0]<.40 and (b+h)[2:].min()>.095 and m[2:].max()<.13 and close>.48, # yi
      h[0]<.12 and openv>.52 and c[1:4].mean()>.12 and l[-1]<.75, # er
      h[0]>.50 and openv>.53 and l[-1]>.80 and l[-1]-close>.55, # san
      h[0]>.66 and close>.53 and m[2:].mean()<.13 and c[-2:].mean()>.06, # si
      h[0]<.10 and close>.71 and l[-1]>.65 and max(frontal)<.04 and m[1:].max()>.025, # wu
      h[0]<.18 and rise>.054 and last<.050 and close>.47 and (m+c)[-2:].mean()>.065, # liu
      h[0]>.46 and (b+h)[-2:].mean()>.12 and close>.44 and m[-2:].mean()<.12, # qi
      h[0]<.14 and openv>.70 and l[-1]<.21 and c[2:5].mean()>.17, # ba
      h[0]>.20 and rise>.044 and last<.06 and close>.47 and (m+c)[-2:].mean()>.065) # jiu
    return (d,t,d,t)if choices[d]else fail
