"""Hand-set phonetic anti-model. The only allowed edit is abstention."""
from pathlib import Path
from functools import lru_cache
import io
import json

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
import voice_cell as vc
import voice_law as law
import vowel_cell as ve
import margin_cell as mc

P=json.loads((Path(__file__).resolve().parent/"speech_gate_weights.json").read_bytes())
EXTRA=P["extra_phones"]
NAMES=vc.SOUNDS_IN_ORDER+tuple(EXTRA)
RIVALS=tuple(P["rivals"].values())
HEADS=("base","extra","main","high","strict","reserve","support_only","rival_only",
       "content","strong","main_rival","main_content")


@lru_cache(None)
def shapes():
    p=np.array(list(EXTRA.values()),dtype=float)
    axis=law.CENTERS
    poles=p[:,None,:3]*np.array(law.CLOCKS)[:,None,None,None]
    widths=np.array([130.,170.,220.])[:,None]
    d=(axis-poles.swapaxes(-2,-1))/widths
    s=(axis+poles.swapaxes(-2,-1))/widths
    return p,law.centered((-10*np.log10(1+d*d)-10*np.log10(1+s*s)).sum(axis=-2))


def anti_costs(x):
    _,cues,spectrum=vc.acoustics(x)
    p,fp=shapes()
    delta=(cues[:,None]-p[:,3:7])/[10.,.34,.35,.43]
    cc=(np.sqrt(1+delta**2)-1) @ np.array([1.05,.65,.96,.77])
    match=spectrum @ fp.swapaxes(-1,-2)/len(law.CENTERS)
    return np.clip(cc[None]+1.1*(.27-match)*p[:,7]+.65,0.,4.)


@lru_cache(None)
def penalty(ratio):
    width=np.arange(vc.N+1)[:,None]-np.arange(vc.N+1)
    n=vc.N*ratio/100
    return np.where((width>=1)&(width<=2.15*n+1),.38*(width-n)**2/n,np.inf)


def align(obs,words,duration):
    """Exact flexible readout of voice_cell, no fixed or unordered alternatives."""
    pos=np.linspace(0,obs.shape[2]-1,vc.N)
    lo,hi=np.floor(pos).astype(int),np.ceil(pos).astype(int)
    f=(pos-lo)[:,None]
    y=obs[:,:,lo]*(1-f)+obs[:,:,hi]*f
    q=np.pad(np.cumsum(y,axis=2),((0,0),(0,0),(1,0),(0,0)))
    scores=[]
    for symbols,rates,time in words:
        if sum(rates)!=100 or len(symbols)!=len(rates):
            raise ValueError("occupancy")
        dp=np.full((*y.shape[:2],vc.N+1),np.inf)
        dp[...,0]=0
        for symbol,rate in zip(symbols,rates,strict=True):
            h=q[...,NAMES.index(symbol)]
            dp=h+((dp-h)[...,None,:]+penalty(rate)).min(-1)
        z=(dp[...,-1]/vc.N).min(axis=1)
        d=min(4.,np.log(duration/time)**2/.35**2)
        scores.append(8*np.rint(4096*z)+np.rint(4096*d))
    return np.stack(scores,axis=-1).astype("i8")


def legacy(x):
    """Recompute the original three speech votes with their same integer formulas."""
    z,dur=vc.costs(x)
    obs=vc.temporal(z)[:2]
    cost=align(obs,vc.WORDS,dur)
    raw,plain=map(int,mc.mc.oc.decisions(cost))
    gaps=mc.gap(cost)
    enabled=np.asarray(ve.evidence_rows(ve.vowel_evidence(x))) @ ve.P["weights"]>0
    old=ve.update(raw,enabled[0])
    fixed=ve.update(plain,enabled[1])
    agree=int(old>=0 and old==raw and old==fixed)
    votes=int(agree and old==plain)
    r=[old,agree,votes,int(gaps[0]) if raw==old else 0,int(gaps.min())]
    return r,cost,obs,dur


def voice_support(raw,digit):
    cfg=P["voice"]
    z=raw-raw.mean()
    z=z/max(1e-15,np.abs(z).max())
    f=np.lib.stride_tricks.sliding_window_view(z,cfg["frame"])[::cfg["step"]].copy()
    f-=f.mean(1)[:,None]
    power=(f*f).sum(1)
    hot=np.flatnonzero(power>power.max()*10**(-cfg["crop_db"]/10.))
    if not len(hot):
        return False
    f=f[hot[0]:hot[-1]+1]
    ms=(len(f)-1)*10+30
    if ms<cfg["min_ms"] or ms>cfg["max_ms"]:
        return False
    spec=np.abs(np.fft.rfft(f*np.hanning(f.shape[1]),1024))**2
    hz=np.fft.rfftfreq(1024,1./16000)
    hiss=spec[:,hz>=2600].sum(1)/(spec[:,hz>=100].sum(1)+1.e-12)
    q=f[:,1:]-.65*f[:,:-1]
    autoc=np.fft.irfft(abs(np.fft.rfft(q,n=1024))**2,n=1024)[:,44:241]
    sums=np.cumsum(q*q,axis=1)
    norm=np.sqrt(sums[:,-241:-44][:,::-1]*(sums[:,-1:]-sums[:,43:240])+1e-18)
    voiced=(autoc/norm).max(1)>=cfg["minimum_periodicity"]
    if voiced.mean()<cfg["minimum_voiced_share"]:
        return False
    edge=int(np.ceil(len(hiss)*cfg["edge_fraction"]))
    if digit in (0,6,7) and hiss[:edge].max()<cfg["minimum_hiss_share"]:
        return False
    if digit==6 and hiss[-edge:].max()<cfg["minimum_hiss_share"]:
        return False
    return True


def features(raw):
    if raw.ndim!=1 or not 480<=len(raw)<=128000 or not np.isfinite(raw).all() or np.ptp(raw)<1.e-8:
        return [-1,0,0,0,0,-1001,0]
    x=resample_poly(raw,1,2,window=("kaiser",5.),padtype="constant")
    if np.max(abs(x-x.mean()))<1.e-8:
        return [-1,0,0,0,0,-1001,0]
    r,c,obs,dur=legacy(x)
    k=r[0]
    if k<0:
        return [*r,-1001,0]
    alt=np.concatenate([obs[:1],vc.temporal(anti_costs(x))[:1]],axis=-1)
    neg=int(align(alt,RIVALS,dur).min())
    win=int(c[0,k])
    advantage=1000*(neg-win)//max(neg,1)
    return [*r,advantage,int(voice_support(raw,k))]


def decode(blob):
    sr,x=wavfile.read(io.BytesIO(blob))
    if sr!=16000 or x.ndim!=1 or x.dtype!=np.int16:
        raise ValueError("16k mono PCM16 required")
    return x.astype("f8")


def infer(blob):
    return features(decode(blob))


def decisions(matrix):
    dummy=np.array([[1,1,900,900],[2,0,200,200]])
    prior=mc.columns(dummy,matrix[:,:5])
    out={k:prior[k][1] for k in HEADS[:6]}
    adv=matrix[:,5]
    support=matrix[:,6].astype(bool)
    hit=adv>=P["min_advantage_permille"]
    strong=adv>=P["strong_advantage_permille"]
    for key,baseline,mask in (
            ("support_only","base",support),("rival_only","base",hit),
            ("content","base",hit & support),("strong","base",strong & support),
            ("main_rival","main",hit),("main_content","main",hit & support)):
        out[key]=np.where(mask,out[baseline],-1)
        if not np.all((out[key]==-1)|(out[key]==out[baseline])):
            raise ArithmeticError("winner change")
    return out
