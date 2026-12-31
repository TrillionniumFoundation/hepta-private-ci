"""Additional physical checks. This is a synthetic stress diagnostic, not an ASR model.
The original vowel test is fixed. Never used to change synthesis or select examples.
"""
import sys,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from grid_voice_lpc import diagnose
def evidence(x):
    y=np.asarray(x,dtype=float).ravel()
    label,_=diagnose(y.copy())
    if label<0:return 'no_vowel',-1
    y=y-y.mean()
    L=len(y)
    def interval(a,b):return y[round(a*L):round(b*L)]
    def rms(z):return np.sqrt(np.mean(z*z)+1e-20)
    reference=rms(interval(.32,.60))
    if reference<1e-7:return 'quiet',-1
    def periodicity(m):
        center=round(L*m)
        z=y[center-400:center+400]
        raw=np.correlate(z,z,mode='full')[len(z)-1:]
        total=np.r_[0,np.cumsum(z*z)]
        lags=np.arange(63,205)
        den=np.sqrt((total[len(z)-lags])*(total[-1]-total[lags])+1e-20)
        return max(raw[lags]/den)
    if np.median([periodicity(t)for t in (.34,.40,.46,.52,.58)])<.56:return 'aperiodic',-1
    if min(rms(interval(.045,.155)),rms(interval(.76,.93)))<.056*reference:return 'no_edges',-1
    # Physical stop cues on a short window. /b,g/ initially, /d,t/ finally.
    # A broad high frequency floor and a clear peak above nearby low points.
    span=interval(0,.185)if label in (0,1)else interval(.71,.99)
    frames=np.lib.stride_tricks.sliding_window_view(span,128)[::32]
    high=np.fft.rfft(frames*np.hanning(128),axis=-1)
    power=np.sqrt(2*np.sum(abs(high[:,13:])**2,axis=1)/128**2/.375)
    if max(power)<.045*reference or np.quantile(power,.20)*2.2>max(power):return 'weak_burst',-1
    if label in (2,3):
        energy=np.sqrt(np.mean(frames**2,axis=1))
        if min(energy[:max(1,np.argmax(power))])>.35*reference:return 'no_closure',-1
    return 'accepted',label

def run():
    from collections import Counter
    import grid_voice as g
    bank={}
    def record(key,label,x):
        reason,pred=evidence(x)
        row=bank.setdefault(key,Counter())
        row['n']+=1;row[reason]+=1;row['correct']+=int(pred==label)
        row['wrong']+=int(pred>=0 and pred!=label)
    for s in range(4):
        for i in range(4):
            raw=g.pcm(i,s)
            for mode in ['direct','no_air','no_voice','neutral','flat']:record(mode,i,g.pcm(i,s,mode=mode))
            record('forced_next',i,g.pcm((i+1)%4,s))
            record('reversed',i,raw[::-1])
            record('tone',i,np.cos(2*np.pi*np.arange(len(raw))*(250+110*i)/16000))
            short=raw.copy()
            short[:len(raw)//4]=0;short[7*len(raw)//10:]=0
            record('vowel_only',i,short)
            y=raw.astype('f8')
            for level in (30,15,5):
                for k in range(5):
                    v=np.random.default_rng(k).standard_normal(len(y))
                    v*=np.linalg.norm(y)/np.linalg.norm(v)*10**(-level/20)
                    record('awgn_%ddB'%level,i,np.clip(np.rint(y+v),-32768,32767))
    return bank
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
