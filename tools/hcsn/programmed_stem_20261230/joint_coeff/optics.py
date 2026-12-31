"""Fixed host arithmetic. Readout consumes only decoded parameters and image pixels."""
from collections import namedtuple
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import stem

Q=1<<24
Hit=namedtuple('Hit','name score lead')
NONE=Hit('',0.,0.)


def resize(m,h,w):
    return np.array(Image.fromarray(m.astype('f4')).resize((w,h),Image.Resampling.BILINEAR),'f8')


def crop(m,c):
    i,j=np.where(m>c.edge)
    if len(i)>=4:
        return m[i.min():i.max()+1,j.min():j.max()+1]
    return None


def plane(x,c):
    if (type(x) is not np.ndarray or x.dtype!=np.uint8 or x.shape!=(c.rows,c.cols)
            or x.max()>6 or int(x.max())-int(x.min())<2):
        return None
    a=x.astype('f8')
    a=(a-a.min())/(a.max()-a.min())
    edge=np.r_[a[0],a[-1],a[1:-1,0],a[1:-1,-1]]
    return crop(1-a if np.median(edge)>c.half else a,c)


def shapes(c):
    yy,xx=(np.mgrid[:c.height,:c.width]+c.half)/c.scale-c.pad
    grid=np.stack((xx,yy),2)
    for name,parts in c.lines:
        for spread in c.spread:
            for shear in c.shear:
                d=np.full(yy.shape,np.inf)
                for s in parts:
                    points=np.array([[i*c.aspect[name],j] for i,j in s])/9.
                    points[:,0]+=shear*(points[:,1]-c.half)
                    for a,b in zip(points[:-1],points[1:]):
                        v=b-a
                        t=(((grid-a)*v).sum(2)/np.dot(v,v)).clip(0,1)
                        d=np.minimum(d,np.sum((grid-a-t[:,:,None]*v)**2,2))
                m=np.clip(c.half+(spread-np.sqrt(d))*c.scale,0,1)
                yield name,resize(crop(m,c),c.rows,c.cols)


def paired(m,c):
    a=np.zeros((c.n,c.n),'f8')
    w=int(np.clip(round(c.high*m.shape[1]/m.shape[0]),c.low,c.high))
    k=(c.n-w)//2
    a[:,k:k+w]=resize(m,c.n,w)
    a=np.rint(a*c.steps)/c.steps
    return np.concatenate([a,a.T],axis=1)


def normalize(v):
    x=v.reshape(len(v),-1)
    unit=(x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-9)).astype('<f4')
    return np.rint(unit.astype('f8')*Q).astype('<i4')


def vectors(marks,c):
    x=np.stack([paired(m,c) for m in marks])
    def recurrent(block):
        z,_=stem.recurrent(.6*np.concatenate((block,-block)),backend='f64',dt=2.)
        a,b=np.split(z.reshape(2*len(block),8,48),2)
        v=a-b
        v[:,1:,:16]-=np.exp(-1.5)*v[:,:-1,:16].copy()
        return normalize(v)
    return np.vstack([recurrent(x[i:i+128]) for i in range(0,len(x),128)]),normalize(x)


def holes(mask,cfg):
    # Foreground is 8-connected, enclosed background components 4-connected.
    h,w=mask.shape
    rest=set(map(tuple,np.argwhere(~mask)))
    found=[]
    while rest:
        todo=[rest.pop()]
        count=total=0
        interior=True
        while todo:
            i,j=todo.pop()
            interior &= (0<i<h-1 and 0<j<w-1)
            count+=1
            total+=i+.5
            for point in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
                if point in rest:
                    rest.remove(point)
                    todo.append(point)
        if interior and count>=cfg.pixels:
            found.append((count/(h*w),total/count/h))
    return sorted(found,reverse=True)


def attr(m,c):
    (lo,mid,hi,large,top,base,up,down,cap_start,cap_end,asym,
     lower,edge,side,stop,bar,tail_min)=c.topology
    counts=np.zeros(9,'i8')
    for t in (lo,mid,hi):
        gaps=holes(m>t,c)
        if len(gaps)>1:
            counts[0]+=1
        elif not gaps:
            counts[4]+=1
        else:
            area,loc=gaps[0]
            if area>=large and top<loc<base:
                counts[1]+=1
            elif loc<up:
                counts[2]+=1
            elif loc>down:
                counts[3]+=1
    h,w=m.shape
    if h<c.min_h or w<c.min_w:
        return counts
    cap=m[round(cap_start*h):round(cap_end*h)]
    horizontal=cap[:,:w//2].mean()-cap[:,(w+1)//2:].mean()
    counts[5]=3*int(horizontal>asym)
    counts[6]=3*int(horizontal<-asym)
    tail=m[round(lower*h):]
    counts[7]=3*int(tail[:,(w+1)//2:].mean()-tail[:,:w//2].mean()>edge)
    middle=m[round(side*h):round(stop*h)]
    counts[8]=3*int(middle.mean(1).max()>bar and tail.mean()<tail_min)
    return counts


def score(x,bank,labels):
    dots=x.astype('i8')@bank.astype('i8').T
    return np.stack([dots[:,labels==k].max(1) for k in range(10)],1).astype('f8')/(Q*Q)


class Reader:
    def __init__(self,c):
        self.cfg=c
        labels,marks=zip(*shapes(c))
        self.ids=np.asarray(labels,'<i4')
        self.extra,self.raw=vectors(marks,c)
        self.bias=c.bias
        for array in (self.extra,self.raw,self.ids,self.bias):
            array.flags.writeable=False

    def digest(self):
        return {k:sha256(a.tobytes()).hexdigest() for k,a in (
               ('registered',self.extra),('raw',self.raw),('labels',self.ids),('signs',self.bias))}

    def decision(self,h):
        return int(h.name) if h.name and h.score>=self.cfg.accept and h.lead>=self.cfg.margin else -1

    def predict(self,images):
        c=self.cfg
        batch=[plane(x,c) for x in images]
        active=[m for m in batch if m is not None]
        names=('signed','plain','alone','raw8')
        if not active:
            return {k:[NONE]*len(batch) for k in names}
        u,v=vectors(active,c)
        a,b=score(u,self.extra,self.ids),score(v,self.raw,self.ids)
        d=np.vstack([attr(m,c) for m in active])@self.bias/(3*Q)
        out={}
        for name,s in zip(names,(a+d,b+d,a,b),strict=True):
            hits=iter([Hit(str(r.argmax()),float(r.max()),float(r.max()-np.partition(r,-2)[-2])) for r in s])
            out[name]=[next(hits) if m is not None else NONE for m in batch]
        return out

    def read(self,image):
        return self.decision(self.predict([image])['signed'][0])
