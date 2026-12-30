"""Post-hoc, waveform-only detector for separated synthetic words. It never gets word counts."""
import numpy as np
from split import segments


def _runs(active,bridge):
    edge=np.diff(np.r_[False,active,False].astype(np.int8))
    runs=[]
    for start,end in zip(np.flatnonzero(edge==1),np.flatnonzero(edge==-1)):
        if runs and start-runs[-1][1]<=bridge:
            runs[-1][1]=int(end)
        else:
            runs.append([int(start),int(end)])
    return runs


def recover(pcm):
    baseline=segments(pcm)
    if len(pcm)<64:
        return baseline
    # 8 ms sliding power, stride 2 ms. The ratio estimate only selects a detector.
    x=pcm.astype(float)
    acc=np.cumsum(np.r_[0,x*x])
    level=(acc[64::16]-acc[:-64:16])/64
    k=len(level)//8
    floor=np.partition(level,k)[k]
    high=np.partition(level,-k-1)[-k-1]
    loud=floor>0 and high<25*floor
    if not loud and baseline and all(1600<=b-a<=4096 for a,b in baseline):
        return baseline
    if high<900:
        return []
    # Very short spans can be noise. Short internal stops may be parts of a single word.
    if loud:
        # On a stationary noise floor, group stronger evidence over long pauses.
        runs=_runs(level>max(30.**2,1.9*floor),5)
        runs=[(a,b) for a,b in runs if b-a>=6]
        step=14
    else:
        runs=_runs(level>max(30.**2,2.5*floor),2)
        runs=[(a,b) for a,b in runs if b-a>=4]
        step=1
    if not runs:
        return []
    # Dynamic programming over all complete partitions. A non-trivial prior is needed:
    # isolated synthetic digits typically occupy 0.2..0.5 s; shorter events are suspect.
    cost=[0.]+[float('inf')]*len(runs)
    back=[None]*(len(runs)+1)
    for j,(_,right) in enumerate(runs,1):
        for i in range(j-1,-1,-1):
            first=runs[i][0]
            width=(right-first+3)*2
            if width>512:
                break
            if width<170:
                continue
            pauses=sum(max(0,(runs[z][0]-runs[z-1][1])*2-60) for z in range(i+1,j))
            local=((width-384)/105)**2+.25+pauses/20.
            proposal=cost[i]+local
            if proposal<cost[j]:
                cost[j],back[j]=proposal,i
    if back[-1] is None:
        return baseline
    spans=[]
    j=len(runs)
    while j:
        i=back[j]
        left=max(0,(runs[i][0]-step)*16)
        right=min(len(x),(runs[j-1][1]+step+3)*16)
        if right-left>4096:
            left+=(right-left-4096)//2
            right=left+4096
        if spans and right>spans[-1][0]:
            mid=(right+spans[-1][0])//2
            spans[-1]=(mid,spans[-1][1])
            right=mid
        spans.append((left,right))
        j=i
    return spans[::-1]


GRID=np.exp(-2j*np.pi*np.arange(1280)[:,None]*np.array([697,770,852,941,1209,1336,1477])/8000)


def dual_tone(samples):
    """Reject the fixed dual-sinusoid format before a forced-choice speech head."""
    if len(samples)<1280:
        return False
    start=(len(samples)-1280)//2
    x=samples[start:start+1280].astype(float)
    e=x@x
    p=np.abs(x@GRID)**2
    lo=max(p[:4])
    hi=max(p[4:])
    return bool(e>0 and .5*hi<lo<2*hi and 2*(lo+hi)>.9*len(x)*e)
