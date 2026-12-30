"""Channel-normalized human-template baseline for a fixed, speaker-separated FSDD panel.

Acoustic decisions take PCM only. No tuning, external inference or file names
in decision rules. The 60 public calibration references are provided by caller.
Explicit negative templates are eight locally synthesized slt words.
"""
from __future__ import annotations

from functools import lru_cache
import subprocess
import numpy as np

DIGITS = ("zero","one","two","three","four","five","six","seven","eight","nine")
NEGATIVES = ("reject","hold","cancel","draft","done","send","previous","no")
WORDS = DIGITS + NEGATIVES
RATE, WINDOW, STEP, FFT, MELS = 8000, 200, 80, 256, 28
WARP = (0.88,0.94,1.00,1.06,1.12)
GAP = 0.035
WARP_REG = 0.12
MIN_GAP, MAX_COST = 0.035, 0.68
TINY = 1e-12
INVALID_COST = 1_000_000.0


def _synthesize(word: str, voice: str = "slt") -> bytes:
    if word not in NEGATIVES or voice not in ("slt","rms"):
        raise ValueError("Only the fixed synthetic development vocabulary is available")
    command = ["ffmpeg","-nostdin","-hide_banner","-loglevel","error",
               "-filter_threads","1","-f","lavfi","-i",f"flite=text={word}:voice={voice}",
               "-ac","1","-ar",str(RATE),"-f","s16le","pipe:1"]
    return subprocess.check_output(command,stdin=subprocess.DEVNULL,timeout=15)


def _active(pcm):
    if not isinstance(pcm,bytes):
        raise TypeError("expected mono 8 kHz raw PCM bytes")
    if len(pcm)%2:
        raise ValueError("incomplete s16le sample")
    if not pcm:
        return None
    x = np.frombuffer(pcm,dtype="<i2").astype(np.float64)/32768
    x -= np.median(x)
    peak = np.max(np.abs(x))
    if peak < 3/32768:
        return None
    x /= peak
    # Locate signal boundaries from sample energy. Never use duration as a word prior.
    local = np.convolve(np.abs(x),np.ones(41)/41,mode="same")
    active = np.flatnonzero(local>=0.0075)
    if active.size==0:
        return None
    x = x[max(0,active[0]-40):active[-1]+41]
    if x.size<WINDOW or np.sum(x*x)<1:
        return None
    return x


@lru_cache(None)
def _mel(scales):
    marks = 700*np.expm1(np.linspace(np.log1p(80/700),np.log1p(3400/700),MELS+2))
    freq = np.fft.rfftfreq(FFT,1/RATE)[None,None,:]*np.asarray(scales)[:,None,None]
    a,b,c = (v[None,:,None] for v in (marks[:-2],marks[1:-1],marks[2:]))
    bank = np.maximum(0,np.minimum((freq-a)/(b-a),(c-freq)/(c-b)))
    return bank/np.maximum(TINY,bank.sum(axis=2,keepdims=True))


def _features(pcm,scales):
    x = _active(pcm)
    if x is None:
        return None
    pre = np.r_[x[:1],x[1:]-0.96*x[:-1]]
    frames = np.lib.stride_tricks.sliding_window_view(pre,WINDOW)[::STEP]
    power = np.abs(np.fft.rfft(frames*np.hamming(WINDOW),FFT))**2
    bands = np.einsum("tf,kmf->ktm",power,_mel(scales),optimize=False)
    # Each band has a stationary noise floor and an unknown microphone gain.
    # Subtract 80% of its estimated 10th percentile and logarithmically compress.
    floor = np.quantile(bands,0.10,axis=1,keepdims=True)
    eps = 1e-6*np.max(bands,axis=(1,2),keepdims=True)+TINY
    logs = np.log(np.maximum(bands-0.8*floor,0.10*floor+eps))
    # Local time smoothing suppresses isolated pitch harmonics and click variation.
    pl = np.pad(logs,((0,0),(1,1),(0,0)),mode="edge")
    smooth = (pl[:,:-2]+2*pl[:,1:-1]+pl[:,2:])/4
    centered = smooth-smooth.mean(axis=1,keepdims=True)
    # Floor at one log-power unit to avoid amplifying almost stationary bands.
    centered /= np.sqrt(1+np.mean(centered**2,axis=1,keepdims=True))
    order = np.arange(0,12)
    dct = np.sqrt(2/MELS)*np.cos(np.pi/MELS*order[:,None]*(np.arange(MELS)+0.5))
    dct[0] *= 0.5
    cep = np.einsum("ktm,cm->ktc",centered,dct,optimize=False)
    # Suppress global channel tilt and retain smooth formant dynamics.
    cep *= np.sqrt(1+order)/(1+(order/8.0)**2)
    padded = np.pad(cep,((0,0),(3,3),(0,0)),mode="edge")
    delta = (padded[:,6:]-padded[:,:-6])*0.5
    features = np.concatenate([cep,delta],axis=-1)
    features /= np.sqrt(np.mean(np.sum(features**2,axis=2),axis=1)[:,None,None]+TINY)
    return np.ascontiguousarray(features)


def _dtw(local):
    """Symmetric DTW. The diagonal costs 2d, axis steps cost d+GAP.

    Every path consumes the same total frame weight. The prefix minimum below
    solves the left-to-right dependency without approximating the recurrence.
    """
    k,n,m = local.shape
    prev = np.full((k,m+1),np.inf)
    prev[:,0] = 0
    for i in range(n):
        d = local[:,i,:]
        steps = d+GAP
        first = np.minimum(prev[:,:-1]+2*d,prev[:,1:]+steps)
        prefix = np.cumsum(steps,axis=1)
        prev[:,1:] = np.minimum.accumulate(first-prefix,axis=1)+prefix
        prev[:,0] = np.inf
    return np.maximum(0,prev[:,-1]/(n+m))


def _distances(x,bank):
    test_sq = np.sum(x*x,axis=2)[:,:,None]
    penalty = WARP_REG*np.abs(np.log(np.array(WARP)))
    out = []
    static = []
    mean = x.mean(axis=1)
    for r in bank:
        reference_sq = np.sum(r*r,axis=1)
        dot = np.einsum("kti,mi->ktm",x,r,optimize=False)
        square = np.maximum(0,test_sq+reference_sq-2*dot)
        local = square/(1+0.45*square)
        out.append(float(np.min(_dtw(local)+penalty)))
        static.append(float(np.min(np.sum((mean-r.mean(axis=0))**2,axis=1)+penalty)))
    return np.array(out),np.array(static)


def _result(costs,reason=None):
    d = [float(z) for z in costs[:10]]
    neg = dict(zip(NEGATIVES,(float(z) for z in costs[10:])))
    two = sorted(range(10),key=d.__getitem__)[:2]
    best,runner = (d[i] for i in two)
    neg_min = min(neg.values())
    gap = (min(runner,neg_min)-best)/(min(runner,neg_min)+best+TINY)
    margin = MIN_GAP-gap
    absolute = (best-MAX_COST)/(best+MAX_COST)
    reject_score = float(np.clip(max(margin,absolute),-1,1)) if reason is None else 1.0
    digit = two[0] if reject_score<0 else None
    if digit is None and reason is None:
        reason = ("negative" if neg_min<=best else
                  "distance" if absolute>=0 else "ambiguous")
    return {"digit":digit,"confidence":abs(reject_score),"costs":d,
            "negative_costs":neg,"reject_cost":neg_min,"reject_score":reject_score,
            "reason":reason}


HEADS = ("first","static","nearest","balanced","competition","selective")


def _pool(d):
    # [three people, ten digits, two takes]. Collapse recordings within person first.
    per_person = d[:60].reshape(3,10,2).min(axis=2)
    sorted_votes = np.sort(per_person,axis=0)
    return (2*sorted_votes[0]+sorted_votes[1])/3


class Reader:
    def __init__(self,templates):
        templates = tuple(templates)
        if len(templates)!=60:
            raise ValueError("expected 3 x 10 x 2 references")
        signals = templates+tuple(_synthesize(w,"slt") for w in NEGATIVES)
        bank = tuple(_features(pcm,(1.0,)) for pcm in signals)
        if any(x is None for x in bank):
            raise ValueError("unusable calibration signal")
        self._bank = tuple(x[0] for x in bank)

    def score(self,pcm:bytes) -> dict:
        """Costs for all ten digits and eight competing negatives. Invalid signal abstains."""
        x = _features(pcm,WARP)
        if x is None:
            return dict(_result([INVALID_COST]*18,"no_signal"),heads={h:None for h in HEADS})
        d,stationary = _distances(x,self._bank)
        pooled = _pool(d)
        neg = d[60:]
        result = _result(np.r_[pooled,neg])
        best = int(np.argmin(pooled))
        result["heads"]={
            "first":int(np.argmin(d[:20:2])),
            "static":int(np.argmin(_pool(stationary))),
            "nearest":int(np.argmin(d[:60].reshape(3,10,2).min(axis=(0,2)))),
            "balanced":best,
            "competition":best if pooled[best]<min(neg) else None,
            "selective":result["digit"],
        }
        return result

    def recognize(self,pcm:bytes) -> tuple[int|None,float]:
        result = self.score(pcm)
        return result["digit"],result["confidence"]
