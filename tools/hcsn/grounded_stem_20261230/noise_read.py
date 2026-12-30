"""One externally segmented isolated token, raw s16le / mono / 16000 Hz.

Only the baseline's 18 slt templates are used. This routine has no access to
a voice index, an augmentation label, a reference waveform ID or the message.
No playback or authorization. The output is '1', '4' or '?'.
"""
from __future__ import annotations
import numpy as np
if __package__:
    from . import receipt_audio as base
else:
    import receipt_audio as base

BRANCHES = ("baseline","tail","onset","loose","final")


def _evidence(pcm):
    if type(pcm) is not bytes or len(pcm)<800 or len(pcm)%2:
        return None
    x = np.frombuffer(pcm,dtype="<i2").astype(float)
    x -= np.median(x)
    peak = np.max(abs(x))
    if peak<3:
        return None
    x /= max(1,peak)
    frames = np.lib.stride_tricks.sliding_window_view(x,400)[::80]
    noise = np.sqrt(np.percentile((frames**2).mean(axis=1),10))
    p = np.abs(np.fft.rfft(frames*np.hanning(400),512))**2
    # One noise bin has expected power sigma^2 times sum(window^2) ~= 150*sigma^2.
    p = np.maximum(0,p-1.7*noise**2*150)
    f = np.fft.rfftfreq(512,1/16000)
    def band(a,b):
        return p[:,(f>=a)&(f<b)].sum(axis=1)
    vocal = band(80,2400)
    ids = np.flatnonzero(vocal>vocal.max()*.025)
    if ids.size<5:
        return None
    interval = slice(ids[0],ids[-1]+1)
    def section(signal):
        return np.array([np.mean(q) for q in np.array_split(signal[interval],5)])
    low = section(np.sqrt(band(80,530)/(vocal+1e-14)))
    mid = section(np.sqrt(band(530,940)/(vocal+1e-14)))
    high = section(np.sqrt(band(1600,3000)/(vocal+band(2400,3000)+1e-14)))
    hiss = np.sqrt(band(2800,7600).max()/vocal.max())
    volume = section(np.sqrt(vocal/vocal.max()))
    return low,mid,high,hiss,volume


def _physical(evidence):
    if evidence is None:
        return False,False,False,False
    low,mid,high,hiss,volume = evidence
    # Heuristics for /w/ onset, vowel body and a low-frequency nasal ending.
    # These are not general-purpose phone labels.
    tail = (hiss<.16 and max(high)<.11 and low[-1]>.90 and
            max(mid[:-1])-mid[-1]>.18)
    onset = low[0]>.55 and high[0]<.08
    nucleus = (max(mid[1:3])>.25 and max(mid[:3])-mid[-1]>.20
               and max(volume[1:3])>.70)
    loose = onset and nucleus and hiss<.18 and max(high)<.14 and low[-1]>.90
    return tuple(map(bool,(tail,tail and onset,loose,tail and onset and nucleus)))


def _original(pcm):
    if type(pcm) is not bytes or not pcm or len(pcm)%2:
        return "?"
    d,margin=base.recognize(pcm)
    if d not in (1,4) or not np.isfinite(margin) or not 0<=margin<=1:
        return "?"
    a,b=float(margin).as_integer_ratio()
    return str(d) if (a*1000000)//b >= (10000 if d==1 else 100000) else "?"


def _merge(original,one):
    if original=="4":
        return "?" if one else "4"
    return "1" if one else "?"


def attempts(pcm:bytes)->dict[str,str]:
    evidence = _evidence(pcm)
    orig = _original(pcm)
    outputs = {"baseline":orig}
    for label,flag in zip(BRANCHES[1:],_physical(evidence),strict=True):
        outputs[label] = _merge(orig,flag) if evidence is not None else "?"
    return outputs


def symbol(pcm:bytes)->str:
    """No identity, word position, runtime transformation or decoder state is accepted."""
    return attempts(pcm)["final"]
