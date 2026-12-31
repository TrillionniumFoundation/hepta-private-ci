"""Sensor heads. No benchmark, generator, observation index, face or target argument."""
from pathlib import Path
from hashlib import sha256
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_counter'))
from counter import Desk,Local,guard
from optics import vectors,Q


def code(frame):
    if type(frame) is not np.ndarray or frame.dtype!=np.uint8 or frame.shape!=(32,32):
        return -1
    bands=frame[2:6,4:28].reshape(2,2,12,2).mean((1,3))
    if np.any(bands.min(0)>70) or np.any(bands.max(0)<180):
        return -1
    return int((bands.argmax(0)*(1<<np.arange(12))).sum())


def thumbnail(frame):
    return np.rint(frame[10:26,8:23]/42.5).astype('u1')


def bound(words,control):
    if words is None or control is None or code(words)!=control:
        return -1
    return control


def same(a,b):
    return a if a>=0 and a==b else -1


def banks(c):
    # Independent nominal stylus shapes, no sampled or reconstructed rack images.
    labels=[]
    items=[]
    yy,xx=np.mgrid[:8,:8]-3.5
    for sign in (-1,1):
        for tangent in (.34,.72,1.12):
            for shift in (-.8,0.,.8):
                delta=abs(xx-sign*tangent*yy-shift)/np.hypot(1,tangent)
                m=np.clip(1.55-delta,0,1)*np.where(abs(yy)>3,.72,1.)
                labels.append(int(sign>0))
                items.append(m)
    h,p=vectors(items,c)
    return np.array(labels),h,p


class Witness:
    def __init__(self):
        self.desk=Desk()
        self.cfg=self.desk.image.cfg
        self.labels,self.signed,self.plain=banks(self.cfg)

    def weights(self):
        return {k:sha256(v.tobytes()).hexdigest() for k,v in (
            ('lever_clock',self.signed),('lever_pixels',self.plain),
            ('lever_address',self.labels.astype('u1')))}|self.desk.image.digest()

    def numeral(self,frames):
        hits=self.desk.image.predict([thumbnail(m) for m in frames])
        return {k:np.asarray([self.desk.image.decision(t) for t in hits[k]],int)
                for k in ('signed','plain')}|{k+'_top':np.asarray([
                    int(t.name) if t.name and t.score>=.55 else -1 for t in hits[k]],int)
                   for k in ('signed','plain')}

    def levers(self,frames):
        tiles=frames[:,8:,4:28].reshape(-1,3,8,3,8).transpose(0,1,3,2,4).reshape(-1,8,8)
        x=np.clip((tiles.astype(float)-45)/155,0.,1.)
        a,b=vectors(x,self.cfg)
        def count(val):
            m=val.reshape(-1,9)
            return np.where(m.min(1)>=0,m.sum(1),-1)
        def bank(v,keys):
            d=v.astype('i8')@keys.astype('i8').T/(Q*Q)
            s=np.stack([d[:,self.labels==k].max(1) for k in (0,1)],1)
            ok=(s.max(1)>=.60)&(abs(s[:,0]-s[:,1])>=.035)
            return count(np.where(ok,s.argmax(1),-1))
        # Support a separate non-template control by the sign of covariance.
        y,z=np.mgrid[:8,:8]-3.5
        avg=lambda w:(x*w).sum((1,2))/np.maximum(x.sum((1,2)),.01)
        covariance=avg(z*y)-avg(z)*avg(y)
        geometric=count(np.where(abs(covariance)>.52,(covariance>0).astype(int),-1))
        return dict(signed=bank(a,self.signed),plain=bank(b,self.plain),geometric=geometric)

    def propose(self,pack):
        tags=pack['tag']
        read={}
        ok={}
        for k in ('a','again','b','rough','shiftA','shiftB'):
            frames=pack[k]
            read[k]=(self.numeral(frames) if k in ('a','again','shiftA') else self.levers(frames))
            ok[k]=np.asarray([code(f) for f in frames])==tags
            for arm,value in read[k].items():
                read[k][arm]=np.where(ok[k],value,-1)
        a,b=read['a'],read['b']
        def both(x,y):
            return np.where((x>=0)&(x==y),x,-1)
        x,y=a['signed'],b['signed']
        # A foreign packet, an unmodified replay and the same pixel content with a local header.
        def foreign(k):
            bad=np.roll(read[k]['signed'],1)
            return np.where(np.roll(tags,1)==tags,bad,-1),bad
        foreign_a,relabel_a=foreign('a')
        foreign_b,relabel_b=foreign('b')
        altered_a,altered_b=read['shiftA']['signed'],read['shiftB']['signed']
        missing=np.full_like(x,-1)
        guard(bound(None,int(tags[0]))==-1)
        return dict(primary=x,secondary=y,joint=both(x,y),loose=both(a['signed_top'],y),
                 copy=both(x,x),another=both(x,read['again']['signed']),
                 pixel_A=a['plain'],pixel_B=b['plain'],pixel_joint=both(a['plain'],b['plain']),
                 pixel_loose=both(a['plain_top'],b['plain']),geometry=b['geometric'],
                 geo_joint=both(x,b['geometric']),no_A=both(missing,y),no_B=both(x,missing),
                 foreign_A=both(foreign_a,y),foreign_B=both(x,foreign_b),
                 retag_B=both(x,relabel_b),retag_both=both(relabel_a,relabel_b),
                 shifted_A=both(altered_a,y),shifted_B=both(x,altered_b),
                 shifted_both=both(altered_a,altered_b),
                 rough_B=read['rough']['signed'],rough_joint=both(x,read['rough']['signed']))

    def individual(self,numeral,lever,tag,query,serial,channel):
        # Safe interactive boundary, independent tag checks on the actual observed frames.
        if type(tag) is not int or not 1<=tag<=4095 or bound(numeral,tag)<0 or bound(lever,tag)<0:
            return np.array([-1,-1,0,0,0],'<i4')
        a=self.numeral(numeral[None])['signed'][0]
        b=self.levers(lever[None])['signed'][0]
        return self.request(int(same(a,b)),query,serial,channel)

    def request(self,x,q,serial,ch):
        status,p=self.desk.plan(int(x),str(q),serial)
        if p is None:
            return np.array([x,-1,0,0,0],'<i4')
        r=self.desk.process(p,ch)
        guard(r.void_read and r.external_actions==0 and r.retired)
        return np.array([x,r.value,int(r.completed_locally),int(r.void_read),int(r.binding)],'<i4')
