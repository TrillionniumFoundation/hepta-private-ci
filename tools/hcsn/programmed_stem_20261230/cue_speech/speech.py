"""Substitute the frozen edited English voice for the old cue's optional speech track."""
from functools import lru_cache
from struct import pack
from typing import NamedTuple

import numpy as np
from cue_organ import emit
from voice_return import model
from voice_output import synthesize


@lru_cache(maxsize=256)
def word(digit,edited=True,speed=1.,pitch=1.):
    if type(digit) is not int or not 0<=digit<10:
        raise ValueError('digit required')
    if speed==1 and pitch==1:
        x=model.render(digit) if edited else synthesize(digit)
    else:
        x=model._make(digit,original=not edited,speed=speed,pitch=pitch)
    if x.ndim!=1 or x.dtype!=np.dtype('<i2') or not 200<=len(x)<=4096:
        raise ValueError('unexpected speech profile')
    x.flags.writeable=False
    return x


def speech(digits,edited=True):
    """Wire-compatible known-boundary payload with the original cue_organ format."""
    if (type(digits) is not tuple or len(digits)!=4 or any(type(i) is not int or not 0<=i<=9 for i in digits)
            or 10*digits[0]+digits[1]>=24 or digits[2]>=6):
        raise ValueError('invalid time')
    chunks=[]
    for t,d in zip(emit.START,digits):
        wave=emit.wave_bytes(word(d,edited))
        chunks.extend((pack('<HH',t,len(wave)),wave))
    return b''.join(chunks)


def render(key,digits):
    tracks=emit.render(key,digits,with_speech=False)
    return tracks+(emit.Cue(key,'speech',speech(digits)),)


class Track(NamedTuple):
    pcm: np.ndarray
    spans: tuple
    clipped: int


def joined(digits,edited,style,speed,pitch,snr,seed):
    """Render a single waveform. Span annotations are for baselines and scoring only."""
    rng=np.random.default_rng(seed)
    words=[word(d,edited,speed,pitch) for d in digits]
    if style=='fixed':
        positions=tuple(t*8 for t in emit.START)
        length=8*emit.LENGTH
    elif style in ('variable','tight'):
        positions=[int(rng.integers(435,1900))]
        for x in words[:-1]:
            pause=rng.integers(64,240) if style=='tight' else rng.integers(800,2300)
            positions.append(positions[-1]+len(x)+int(pause))
        length=positions[-1]+len(words[-1])+int(rng.integers(544,1800))
    else:
        raise ValueError('unknown timing condition')
    spans=tuple((p,p+len(x)) for p,x in zip(positions,words,strict=True))
    samples=np.zeros(length,dtype='<i2')
    for (a,b),x in zip(spans,words,strict=True):
        samples[a:b]=x
    clips=0
    if snr is not None:
        # Populate gaps as well. Sigma follows the joined active words' RMS.
        noise=rng.standard_normal(length)
        rms=np.mean(np.concatenate(words).astype(float)**2)**.5
        z=np.rint(samples+(rms*10**(-snr/20))*noise)
        clips=int(np.count_nonzero((z<-32768)|(z>32767)))
        samples=np.clip(z,-32768,32767).astype('<i2')
    return Track(samples,spans,clips)
