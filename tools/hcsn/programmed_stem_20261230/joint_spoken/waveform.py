"""Mono PCM/WAV entry points without paths, device operations or collection."""
from hashlib import sha256
import numpy as np
import io,wave

RATES=(8000,11025,12000,16000,22050,24000,32000,44100,48000)


def pin(b):
    return sha256(b).hexdigest()


def need(x):
    if not x:
        raise ValueError('unsupported acoustic input')


def pcm(v,rate):
    need(type(rate) is int and rate in RATES)
    need(type(v) is np.ndarray and v.ndim==1 and v.dtype==np.dtype('<i2'))
    need(rate//40<=len(v)<=4*rate)
    if rate!=8000:
        from scipy.signal import resample_poly
        v=np.rint(resample_poly(v.astype('f8'),8000,rate)).clip(-32768,32767).astype('<i2')
    need(200<=len(v)<=32000 and np.ptp(v.astype('i4'))>=32)
    return v


def from_wave(b):
    need(type(b) is bytes and 44<=len(b)<=420000 and b[:4]==b'RIFF' and b[8:12]==b'WAVE')
    need(int.from_bytes(b[4:8],'little')+8==len(b))
    with wave.open(io.BytesIO(b),'rb') as w:
        need((w.getnchannels(),w.getsampwidth(),w.getcomptype())==(1,2,'NONE'))
        n=w.getnframes()
        v=np.frombuffer(w.readframes(n),'<i2')
        need(len(v)==n)
        return pcm(v,w.getframerate())
