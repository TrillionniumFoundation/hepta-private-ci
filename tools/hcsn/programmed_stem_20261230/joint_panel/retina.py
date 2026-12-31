"""Palette-agnostic raster proposals and directly registered HCSN readout."""
from dataclasses import dataclass
from pathlib import Path
import sys
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import stem
from lexicon import CAPTIONS,PLACES,STATES,REQUIRED

Q=1<<24


def need(ok):
    if not ok:
        raise ValueError('unsupported raster')


def runs(which,gap=0):
    idx=np.flatnonzero(which)
    if not idx.size:
        return []
    return [(int(a[0]),int(a[-1])+1) for a in np.split(idx,np.flatnonzero(np.diff(idx)>gap+1)+1)]


def crop(ink):
    active=ink>.38
    yy,xx=np.where(active)
    need(len(yy)>=4)
    return ink[yy.min():yy.max()+1,xx.min():xx.max()+1]


def resize(ink,h,w):
    return np.array(Image.fromarray(ink.astype('f4')).resize((w,h),Image.Resampling.BILINEAR),'f8')


@dataclass
class Tile:
    x: int
    y: int
    ink: np.ndarray

    @property
    def h(self):
        return self.ink.shape[0]

    @property
    def w(self):
        return self.ink.shape[1]


def extract(rgb):
    need(type(rgb) is np.ndarray and rgb.dtype==np.dtype('u1') and rgb.ndim==3 and
         rgb.shape[2]==3 and 96<=rgb.shape[0]<=1400 and 128<=rgb.shape[1]<=1800)
    g=(rgb[:,:,0].astype('i2')+2*rgb[:,:,1].astype('i2')+rgb[:,:,2])//4
    background=int(np.median(g))
    contrast=(g-background)*(1 if background<128 else -1)
    ink=np.clip((contrast.astype('f4')-36)/140,0.,1.)
    mask=ink>.38
    rows=runs(mask.any(1),3)
    need(1<=len(rows)<=40)
    result=[]
    for top,bottom in rows:
        h=bottom-top
        if h<5:
            continue
        blocks=runs(mask[top:bottom].any(0),max(8,round(h*.86)))
        need(len(blocks)<=32)
        for left,right in blocks:
            pos=np.flatnonzero(mask[top:bottom,left:right].any(1))
            if pos[-1]-pos[0]<4:
                continue
            result.append(Tile(left,top+int(pos[0]),ink[top+pos[0]:top+pos[-1]+1,left:right]))
    need(8<=len(result)<=60)
    return result


def project(marks,width,backend='f64'):
    # Each column of a registered glyph or short expression drives 12 cells.
    sizes=np.array([m.shape[1]/m.shape[0] for m in marks])
    grid=np.stack([resize(m,12,width).T for m in marks])
    drive=grid-.75*grid.mean((1,2),keepdims=True)
    z,_=stem.recurrent(.8*np.concatenate((drive,-drive)),backend=backend,dt=2.)
    a,b=np.split(z,2)
    h=a-b
    h[:,1:,:12]-=np.exp(-1.5)*h[:,:-1,:12].copy()
    def norm(m):
        raw=m.reshape(len(grid),-1)
        unit=raw/np.maximum(np.linalg.norm(raw,axis=1,keepdims=True),1.e-12)
        return np.rint(unit*Q).astype('<i4')
    return sizes,norm(h),norm(drive)


class Bank:
    def __init__(self,items,width):
        self.names=tuple(dict.fromkeys(k for k,v in items))
        self.ids=np.array([self.names.index(k) for k,v in items])
        self.width=width
        self.marks=[crop(m) for k,m in items]
        self.ratios,self.full,self.raw=project(self.marks,width)

    def classify(self,marks,*,controls=False):
        ratios,x,y=project(marks,self.width)
        cost=(.22 if self.width==24 else .95)*(np.log(ratios[:,None]/self.ratios))**2
        def values(vec,keys):
            # Q24 states and weights. Products accumulated in F64 for throughput.
            sim=vec.astype('f8')@keys.astype('f8').T/(Q*Q)-cost
            s=np.stack([sim[:,self.ids==i].max(1) for i in range(len(self.names))],1)
            return s
        def decision(s):
            return [Hit(self.names[k],float(row[k]),float(row[k]-np.partition(row,-2)[-2]))
                    for row,k in zip(s,np.argmax(s,axis=1))]
        full=values(x,self.full)
        raw=values(y,self.raw)
        if not controls:
            return decision(full),decision(raw)
        # Swap the 6 and 9 prototype blocks at fixed class addresses, in memory.
        swapped=self.full.copy()
        i,j=(self.ids==self.names.index(d) for d in ('6','9'))
        swapped[i],swapped[j]=self.full[j],self.full[i]
        return (decision(full),decision(raw),decision(full[:,:11]),decision(values(x,swapped)))


@dataclass(frozen=True)
class Hit:
    name: str
    score: float
    lead: float

    def ok(self,threshold=.48,margin=.025):
        return self.score>=threshold and self.lead>=margin


def pieces(ink):
    cut=runs((ink>.38).any(0))
    if not 3<=len(cut)<=6:
        return []
    return [crop(ink[:,a:b]) for a,b in cut]


def group(tiles,hits,mode):
    pairs={}
    for i,(r,t) in enumerate(zip(tiles,hits)):
        if t.name not in REQUIRED or not t.ok():
            continue
        need(t.name not in pairs)
        candidates=[]
        for j,q in enumerate(tiles):
            if mode=='across':
                dy=abs((r.y+r.h/2)-(q.y+q.h/2))
                if r.x+r.w<q.x and dy<.64*max(q.h,r.h):
                    candidates.append((q.x-r.x-r.w,j))
            else:
                if r.y+r.h<q.y and abs(q.x-r.x)<1.1*max(q.h,r.h):
                    candidates.append((q.y-r.y-r.h,j))
        need(candidates)
        gap,next_id=min(candidates)
        need(gap<(19 if mode=='across' else 5)*r.h)
        pairs[t.name]=next_id
    need(set(pairs)==set(REQUIRED) and len(set(pairs.values()))==len(REQUIRED))
    return pairs


def validate(semantic,digits,permissive=False):
    phase,site,action=semantic
    need(permissive or all(t.ok(.51,.035) for t in semantic))
    need(phase.name in STATES and action.name=='unobserved')
    active=phase.name in ('hypothesis','stored')
    need(permissive or not active or site.score>=.70)
    need(site.name in PLACES if active else site.name=='hidden')
    ticket,time=digits
    need(3<=len(ticket)<=6 and len(time)==5)
    need(permissive or all(t.ok(.55,.022) for t in ticket+time))
    number=''.join(t.name for t in ticket)
    clock=''.join(t.name for t in time)
    need(number.isdigit() and clock[2]==':' and clock[:2].isdigit() and clock[3:].isdigit())
    need(int(clock[:2])<24 and int(clock[3:])<60)
    return phase.name,site.name if active else None,number,clock


class Reader:
    """No rendering arguments, source tokens, bounding boxes, language or target string."""
    def __init__(self,words,digits):
        self.words=words
        self.digits=digits

    def inspect(self,rgb,old=None):
        tiles=extract(rgb)
        heads=self.words.classify([r.ink for r in tiles])
        probes={}
        for j,hits in enumerate(heads):
            for mode in ('across','below'):
                try:
                    probes[j,mode]=group(tiles,hits,mode)
                except ValueError:
                    continue
        digitMap={}
        marks=[]
        for pair in probes.values():
            for key in ('ticket','time'):
                i=pair[key]
                if i not in digitMap:
                    try:
                        seq=pieces(tiles[i].ink)
                    except ValueError:
                        seq=[]
                    digitMap[i]=list(range(len(marks),len(marks)+len(seq)))
                    marks.extend(seq)
        raw=([],[],[],[])
        if marks:
            raw=self.digits.classify(marks,controls=True)
        legacy=old.classify(marks) if old and marks else []
        outcomes={}
        for name in ('full','raw','across','permissive','digitsOnly','scramble','legacy'):
            if name=='legacy' and not old:
                continue
            branch=int(name=='raw')
            hits=heads[branch]
            valid=[]
            for (m,layout),pair in probes.items():
                if m!=branch or name=='across' and layout!='across':
                    continue
                idx=[pair[k] for k in ('phase','place','action')]
                semantic=[hits[k] for k in idx]
                source=legacy if name=='legacy' else raw[{'digitsOnly':2,'scramble':3}.get(name,branch)]
                numeric=[[source[i] for i in digitMap[pair[k]]] for k in ('ticket','time')]
                try:
                    valid.append(validate(semantic,numeric,name=='permissive'))
                except ValueError:
                    continue
            outcomes[name]=valid[0] if len(valid)==1 else None
        return outcomes,tiles,heads,probes,raw,digitMap

    def read(self,rgb):
        try:
            fields=self.inspect(rgb)[0]['full']
        except ValueError:
            fields=None
        phase,site,ticket,clock=fields or ('unknown',None,None,None)
        return dict(status=phase,answer=site,ticket=ticket,time=clock,
                    execution='unobserved',completed=False,external_actions=0,authority='DENY_ALL')
