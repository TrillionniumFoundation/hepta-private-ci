"""Alternative receiver. Public methods take a single RGB plane stack."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageFilter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_panel'))
from display import SEEN,stamp
from register import write
from retina import Tile,Bank,crop,group,runs,validate,need,extract
from lexicon import phrases


def transformed(label,face,z,ratio):
    ink=stamp(label,face,z)
    x,y=ink.size
    padded=Image.new('L',(x+6,y+6))
    padded.paste(ink,(3,3))
    shape=(max(1,round((x+6)*ratio)),max(1,round((y+6)*ratio)))
    small=padded.filter(ImageFilter.GaussianBlur(.48)).resize(shape,Image.Resampling.BILINEAR)
    values=np.asarray(small,'f4')
    return values/np.maximum(1.,values.max())


def small_bank(entries,width):
    items=[]
    for k,label in entries:
        for face in SEEN:
            if ord(label[0])>255 and face!='han':
                continue
            for z in (19,26):
                try:
                    mark=crop(transformed(label,face,z,.65))
                    items.append((k,mark))
                except ValueError:
                    pass
    weights=Bank(items,width)
    weights.marks=()
    return weights


def regions(rgb):
    need(type(rgb) is np.ndarray and rgb.dtype==np.dtype('u1') and rgb.ndim==3 and
         rgb.shape[2]==3 and 96<=rgb.shape[0]<=1400 and 128<=rgb.shape[1]<=1800)
    g=(rgb[:,:,0].astype('i2')+2*rgb[:,:,1].astype('i2')+rgb[:,:,2])//4
    bright=np.median(g)>127
    background=np.percentile(g,80 if bright else 20)
    x=(background-g.astype('f4'))*(1 if bright else -1)
    top=np.percentile(x,99.85)
    need(top>58)
    x=np.clip((x-15)/(top-15),0,1).astype('f4')
    mask=x>.27
    result=[]
    ybands=runs(mask.any(1),2)
    need(2<=len(ybands)<=40)
    for start,stop in ybands:
        if stop-start<4:
            continue
        for left,right in runs(mask[start:stop].any(0),max(5,round((stop-start)*.80))):
            idx=np.flatnonzero(mask[start:stop,left:right].any(1))
            y=start+idx[0]
            if idx[-1]-idx[0]<3:
                continue
            part=x[y:start+idx[-1]+1,left:right]
            result.append(Tile(left,int(y),part/max(.5,float(part.max()))))
    need(8<=len(result)<=60)
    return result


def cuts(mark,clock):
    # Choose a stable vertical split without looking at any character prediction.
    spectrum=mark.max(axis=0)
    choices={}
    for level in (.18,.26,.34,.42,.50,.58,.66):
        groups=runs(spectrum>level)
        count=len(groups)
        if not 3<=count<=6 or (clock and count!=5):
            continue
        try:
            glyphs=[]
            for a,b in groups:
                v=mark[:,a:b]
                glyphs.append(crop(v/max(.5,float(v.max()))))
        except ValueError:
            continue
        h=np.array([x.shape[0] for x in glyphs])
        w=np.array([x.shape[1] for x in glyphs])
        use=np.arange(count)!=2 if clock else np.ones(count,bool)
        ratios=w[use]/h[use]
        loss=(np.abs(ratios-.65).mean()+.32*abs(level-.36)
              +.6*(1-h[use].min()/h[use].max()))
        choices.setdefault(count,[]).append((float(loss),glyphs))
    need(choices)
    count=min(choices,key=lambda n:min(a[0] for a in choices[n])-.045*len(choices[n]))
    return min(choices[count],key=lambda a:a[0])[1]


def identify(rgb,words,digits,normalize=True,multi=True,raw=False):
    from retina import pieces
    tiles=regions(rgb) if normalize else extract(rgb)
    choice=int(raw)
    labels=words.classify([t.ink for t in tiles])[choice]
    valid=[]
    for mode in ('across','below'):
        try:
            which=group(tiles,labels,mode)
            items=[tiles[which[k]].ink for k in ('ticket','time')]
            segments=[cuts(im,j==1) if multi else pieces(im) for j,im in enumerate(items)]
            need(all(segments))
            hits=digits.classify(segments[0]+segments[1])[choice]
            n=len(segments[0])
            semantic=[labels[which[k]] for k in ('phase','place','action')]
            answer=validate(semantic,[hits[:n],hits[n:]])
            valid.append((answer,tiles[which['place']].ink))
        except ValueError:
            continue
    return valid[0] if len(valid)==1 else (None,None)



def planned_digits():
    # Geometric alternatives: a one without a foot, and a five with a flat cap.
    # All centerlines are authored independently of the test text and font files.
    centers={'1':((.10,.23),(.68,.05),(.68,.99)),
             '5':((.85,.06),(.21,.06),(.14,.44),(.44,.405),(.70,.45),
                  (.85,.56),(.87,.72),(.77,.86),(.58,.93),(.31,.94),(.07,.86))}
    for name,path in centers.items():
        for w in ((4,5,6) if name=='1' else (7,8,9)):
            for spread in (.60,.95):
                for phase in (-.35,.12,.48):
                    h=13
                    points=np.array(path)*np.array((w,h))
                    points[:,0]+=phase
                    yy,xx=np.mgrid[:h,:w]+.5
                    grid=np.stack([xx,yy],-1)
                    distance=np.full(xx.shape,np.inf)
                    for a,b in zip(points[:-1],points[1:]):
                        t=np.clip(np.sum((grid-a)*(b-a),axis=2)/np.sum((b-a)**2),0,1)
                        distance=np.minimum(distance,np.linalg.norm(grid-a-t[:,:,None]*(b-a),axis=2))
                    mark=np.clip(.5+(spread-distance)/1.65,0,1)
                    yield name,mark/mark.max()


def assembled():
    # Do not displace any original competing row.
    items=[(c,np.asarray(stamp(c,f,z),'f4')/255)
           for c in '0123456789:OIS' for f in SEEN for z in (19,26)]
    extra=list(planned_digits())
    table=Bank(items+extra,12)
    return table

class Reader:
    def __init__(self):
        self.original=write()
        self.original.words.marks=self.original.digits.marks=()
        self.combined=assembled()
        self.words=small_bank(phrases(),24)
        self.digits=small_bank([(k,k) for k in '0123456789:OIS'],12)

    def one(self,rgb,*,normalize=True,multi=True,raw=False,shrink=None,edited=True):
        try:
            bank=self if shrink else self.original
            digits=self.combined if edited else bank.digits
            return identify(rgb,bank.words,digits,normalize,multi,raw)
        except ValueError:
            return None,None

    def read(self,rgb):
        fields=self.one(rgb)[0]
        return record(fields)


def record(fields):
    status,site,ticket,clock=fields or ('unknown',None,None,None)
    return dict(status=status,answer=site,ticket=ticket,time=clock,
                execution='unobserved',completed=False,authority='DENY_ALL',external_actions=0)
