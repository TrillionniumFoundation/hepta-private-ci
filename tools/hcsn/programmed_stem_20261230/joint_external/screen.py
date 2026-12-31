"""Exploratory reject gate for the normalized scan format, after development."""
import numpy as np
from front import NONE,isolate,decision,Front,check
from measure import collect,tally,gated,compact
from review import control
from display import SEEN,stamp
from retina import resize,crop
from signs import Layer
from ears import Paired,combine


def admit(image):
    m=isolate(image)
    if m is None or min(m.shape)/max(m.shape)<.75:
        return False
    return (np.abs(np.diff(m,axis=1)).mean()+np.abs(np.diff(m,axis=0)).mean())<=.54


def apply(images,hits):
    mask=[admit(x) for x in images]
    return {k:[u if ok else NONE for ok,u in zip(mask,hits[k],strict=True)]
            for k in ('signed','plain')}


class Screened(Paired):
    def read(self,image,pcm):
        return super().read(image if admit(image) else None,pcm)


def negatives():
    # The plain-letter and i.i.d. noise results were examined during development.
    # Evaluate a second independent set with block correlation and stretched letters.
    letters=[]
    for face in SEEN:
        for label in 'OISXZBGTVAHK':
            for size in (19,26):
                a=crop(np.array(stamp(label,face,size),'f4')/255)
                letters.append(np.rint(6*resize(a,16,15)).clip(0,6).astype('u1'))
    def samples(seed,h,w):
        for m in np.random.default_rng(seed).integers(0,7,(200,h,w),dtype='u1'):
            yield np.rint(resize(m,16,15)).clip(0,6).astype('u1')
    sets=dict(letters=letters,uniform=list(samples(93742,16,15)),
              correlated=list(samples(87214,6,5)),fine=list(samples(24862,14,14)))
    baseline=Front()
    layer=Layer(baseline)
    result=control()
    for k,images in sets.items():
        plain=collect(layer,images)
        seen=apply(images,plain)
        before=collect(baseline,images)|plain
        accepts={name:compact(gated(u)>=0) for name,u in before.items()}
        if k in result:
            check(result[k]['accepted']==accepts)
        result[k]=dict(n=len(images),accepted=accepts,screen_pass=sum(map(int,map(admit,images))),
                       screened={name:compact(gated(u)>=0) for name,u in seen.items()})
    return result


def compare(images,hits,y):
    guarded=apply(images,hits)
    return {k:tally(y,gated(row)) for k,row in guarded.items()}
