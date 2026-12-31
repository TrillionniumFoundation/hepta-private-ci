"""Frozen inference. The caller supplies PCM samples or WAV bytes, never a recording name."""
import base64,json,struct,wave,zlib
import numpy as np
from features import fields,Reference,HERE
from waveform import need,pin,pcm,from_wave
from quadratic import front,infer,gate,DIM

CUTOFF=.40
GAP=.18
ROWS=1+DIM+DIM*(DIM+1)//2


def report(d=-1):
    return dict(status='hypothesis' if d>=0 else 'unknown',digit=int(d) if d>=0 else None,
                authority='DENY_ALL',external_actions=0)


def decide(score):
    return gate(score,CUTOFF,GAP)


def stored():
    head=json.loads((HERE/'HEAD.json').read_bytes())
    z=''.join((HERE/f'part{k}.base64').read_text().strip() for k in (0,1))
    b=zlib.decompress(base64.b64decode(z,validate=True))
    need(len(b)==2*ROWS*10 and pin(b)==head['assignment'])
    return np.frombuffer(b,'<i2').reshape(ROWS,10)


def eligible(rows,states):
    def flips(w):
        s=w>w.mean()
        return np.count_nonzero(s[1:]!=s[:-1])
    return (states['contrast']>=2.2)&np.asarray([flips(w)>=4 for w in rows])


class Spoken:
    def __init__(self,page):
        self.ref=Reference(page)
        self.weight=stored()

    def _hear(self,x):
        view=fields(self.ref,[x])
        if not eligible([x],view)[0]:return report()
        return report(decide(infer(front(view),self.weight))[0])

    def hear_pcm(self,samples,rate):
        try:return self._hear(pcm(samples,rate))
        except (ValueError,OverflowError,TypeError):return report()

    def hear_wav(self,data):
        try:return self._hear(from_wave(data))
        except (ValueError,OverflowError,TypeError,struct.error,EOFError,wave.Error):return report()
