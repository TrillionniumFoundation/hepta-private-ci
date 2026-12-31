"""Frozen image-only transfer. No position, file names, language or query IDs."""
from pathlib import Path
import sys
from hashlib import sha256
import numpy as np
HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
sys.path.insert(0,str(ENGINE/'joint_panel2'))
from enhance import assembled
from retina import crop,Hit
from old import Legacy,raster
from acoustic import classes,field,q24

ARTIFACT='cba842bfdda5118b9791e83689dc19081d17585a083d084f108d116762173ce8'
DATA=ENGINE.parent/'work/joint/read10.u8'
DIGITS=tuple('0123456789')


def check(ok):
    if not ok:
        raise ValueError('invalid transfer fixture')


def isolate(x):
    """UCI Multiple Features pixel counts. Each cell counts at most 2x3 pixels."""
    if (type(x) is not np.ndarray or x.dtype!=np.uint8 or x.shape!=(16,15)
            or x.max()>6 or int(x.max())-int(x.min())<2):
        return None
    plane=x.astype('f8')
    plane=(plane-plane.min())/(plane.max()-plane.min())
    border=np.r_[plane[0],plane[-1],plane[1:-1,0],plane[1:-1,-1]]
    if np.median(border)>.5:
        plane=1-plane
    try:
        return crop(plane)
    except ValueError:
        return None


def pick(scores):
    return [Hit(str(row.argmax()),float(row.max()),float(row.max()-np.partition(row,-2)[-2]))
            for row in scores]


def decision(hit):
    return int(hit.name) if hit.name in DIGITS and hit.ok(.55,.022) else -1


NONE=Hit('',0.,0.)


class Front:
    def __init__(self):
        check(sha256(DATA.read_bytes()).hexdigest()==ARTIFACT)
        self.original=Legacy(DATA)
        self.panel=assembled()

    def fingerprint(self):
        def hashof(a):
            return sha256(a.tobytes()).hexdigest()
        return dict(image=ARTIFACT,old=self.original.digest,
                    panel_HCSN=hashof(self.panel.full),panel_direct=hashof(self.panel.raw),
                    ids=hashof(self.panel.ids.astype('<i4')),ratio=hashof(self.panel.ratios))

    def optical(self,marks):
        tiny=np.stack([raster(m) for m in marks])
        paired=np.concatenate([tiny,tiny.transpose(0,2,1)],2)
        return pick(classes(q24(field(paired)),self.original.bank,self.original.labels))

    def predict(self,images):
        samples=[isolate(x) for x in images]
        valid=[m for m in samples if m is not None]
        keys=('joint','panel','direct')
        if not valid:
            return {name:[NONE]*len(samples) for name in keys}
        old=self.optical(valid)
        learned_free=self.panel.classify(valid)
        result={}
        for name,hits in zip(keys,(old,*learned_free),strict=True):
            it=iter(hits)
            result[name]=[NONE if m is None else next(it) for m in samples]
        return result

    def one(self,image):
        return {name:decision(row[0]) for name,row in self.predict([image]).items()}
