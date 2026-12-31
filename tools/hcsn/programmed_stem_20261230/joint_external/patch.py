"""Reversible extra keys for the original 384-coordinate optical arm."""
from hashlib import sha256
import numpy as np
from front import raster,field,q24,pick,classes,isolate,NONE
from retina import Bank
from strokes import entries


def vectors(marks):
    tiny=np.stack([raster(m) for m in marks])
    x=np.concatenate([tiny,tiny.transpose(0,2,1)],2)
    return q24(field(x)),q24(field(x,'raw'))


class Patch:
    def __init__(self,front):
        self.base=front.original
        items=list(entries())
        self.table=Bank(items,12)
        self.ids=np.array([int(k) for k,_ in items])
        self.extra,self.raw=vectors([m for _,m in items])
        self.union=np.concatenate((self.base.bank,self.extra))
        self.labels=np.r_[self.base.labels,self.ids]
        assert not np.shares_memory(self.base.bank,self.union)
        self.active=True

    def switch(self,flag):
        if type(flag) is not bool:
            raise ValueError('boolean flag required')
        self.active=flag

    def digest(self):
        return {k:sha256(a.tobytes()).hexdigest() for k,a in [
            ('registered',self.extra),('raw',self.raw),('labels',self.ids.astype('<i4')),
            ('overlay',self.union),('panel',self.table.full),('direct',self.table.raw)]}

    def predict(self,images):
        samples=[isolate(x) for x in images]
        marks=[m for m in samples if m is not None]
        names=('overlay','alone','raw8','clock12','raw12')
        if not marks:
            return {name:[NONE]*len(samples) for name in names}
        u,v=vectors(marks)
        mixed=(self.union,self.labels) if self.active else (self.base.bank,self.base.labels)
        arm=pick(classes(u,*mixed))
        matches=pick(classes(u,self.extra,self.ids))
        direct=pick(classes(v,self.raw,self.ids))
        branch=self.table.classify(marks)
        result={}
        for k,hits in zip(names,(arm,matches,direct,*branch),strict=True):
            it=iter(hits)
            result[k]=[NONE if m is None else next(it) for m in samples]
        return result
