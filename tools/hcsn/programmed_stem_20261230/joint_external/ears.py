"""Single digit microphone substitute for evaluation. Accepts PCM only."""
from hashlib import sha256
import numpy as np
from front import DATA,ARTIFACT,ENGINE,check,pick,decision,NONE,classes
from image import restore
from acoustic import old_window
from voice_output import synthesize


def voice(hit):
    return int(hit.name) if hit.score>.56 and hit.lead>.05 else -1


def combine(eye,ear,mode='agreement',prior=NONE):
    v=decision(eye)
    a=voice(ear)
    if mode=='loose':
        v=int(eye.name) if eye.name in tuple('0123456789') else -1
    elif mode=='veto':
        if decision(prior) not in (-1,v):
            return -1
    elif mode!='agreement':
        raise ValueError('unsupported combination')
    return a if a==v and a>=0 else -1


class Ear:
    def __init__(self):
        check(sha256(DATA.read_bytes()).hexdigest()==ARTIFACT)
        archive,self.keys,self.ids=restore(DATA)
        weights=archive.parts['voice_output/WEIGHTS.json']
        check(weights==(ENGINE/'voice_output/WEIGHTS.json').read_bytes())
        self.fingerprint=dict(source=sha256(weights).hexdigest(),decoder=sha256(self.keys.tobytes()).hexdigest())

    def batch(self,pcm):
        ok=[type(w) is np.ndarray and w.dtype==np.dtype('<i2') and w.ndim==1
            and 200<=len(w)<=4096 and np.ptp(w.astype('i4'))>64 for w in pcm]
        valid=[w for w,k in zip(pcm,ok) if k]
        if not valid:
            return [NONE]*len(ok)
        hits=iter(pick(classes(old_window(valid),self.keys,self.ids)))
        return [next(hits) if k else NONE for k in ok]


class Paired:
    """Read one pair. There is no command path, even if both inputs agree."""
    def __init__(self):
        from front import Front
        from signs import Layer
        self.ear=Ear()
        self.front=Front()
        self.layer=Layer(self.front)

    def read(self,image,pcm):
        eye=self.layer.predict([image])['signed'][0]
        heard=self.ear.batch([pcm])[0]
        key=combine(eye,heard)
        return dict(status='hypothesis' if key>=0 else 'repeat',
                    digit=None if key<0 else key,
                    authority='DENY_ALL',external_actions=0,completed=False)
