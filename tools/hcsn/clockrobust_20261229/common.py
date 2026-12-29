"""Install signed value columns and their uncalibrated page references in a real Resident."""
from hashlib import sha256
import json
import math
import numpy as np

from ..multihop_20261229.facts import D,L,PAGES,USED,START,check,records,tables,questions,codes,direct
from ..multihop_20261229.physical import Resident,block,destination,GAIN,CLOCK

F='<f4'
DRIFT=np.float32(2**-10)
LAYOUTS={'plain':0,'shared':1,'eight':8}
MODES=('plus10','minus10','zero','fp16','plus6','minus6','plus4','minus4',
       'page','phase','random','aligned')


def digest(paths):
    return sha256(json.dumps(paths,separators=(',',':')).encode()).hexdigest()


def outcomes(paths,gold):
    check(len(paths)==len(gold),'query count')
    result=dict(exact=0,short=0,extra=0,wrong=0)
    for a,b in zip(paths,gold):
        if a==b:
            result['exact']+=1
        elif any(x!=y for x,y in zip(a,b)):
            result['wrong']+=1
        elif len(a)<len(b):
            result['short']+=1
        else:
            result['extra']+=1
    return result


def columns(g):
    return np.r_[np.arange(START+32*g,START+32*(g+1)),np.arange(1+16*g,1+16*(g+1))]


def probes(q):
    return [q[i] for i in np.linspace(0,len(q)-1,48,dtype=int)]


class Graph:
    def __init__(self,kit,source,key,writer):
        rows=records(source,key)
        ks,old,edits=tables(rows)
        active={**old,**edits}
        self.q=questions(rows)
        self.reference=direct(active,self.q)
        self.sizes=[len(ks[j::PAGES]) for j in range(PAGES)]
        self.key=key
        check(max(self.sizes)<=D-8 and all(active.values()),'capacity or conflict')
        self.m=Resident(kit)
        self.layout=self.m.configure(ks)
        self.m.output_columns=PAGES*D
        tags=np.concatenate([codes([k[0] for k in ks],32),codes([k[1] for k in ks],16)],axis=1)
        self.samples=probes(self.q)
        rng=np.random.default_rng(290731)
        self.noise=rng.uniform(-float(DRIFT),float(DRIFT),size=(L,D)).astype(F)
        for i in range(L):
            g,page=divmod(i,PAGES)
            n=self.sizes[page]
            drive=self.tensor(i,'drive.weight')
            b=self.tensor(i,'drive.bias')
            drive[:,:USED]=0
            norm=math.sqrt((608+32*g)/D+1e-6)
            drive[:n,columns(g)]=np.float32(GAIN*norm)*tags[page::PAGES]
            b.fill(-GAIN)
            b[:n]=-47*GAIN
        indices=[(j%PAGES)*D+j//PAGES for j in range(len(ks))]
        _,self.writes=self.m.overwrite(indices,[active[k] for k in ks],writer)
        self.writer=writer.report

    def tensor(self,i,op):
        return self.m.tensors[block(i,op)]

    def set_layout(self,layout):
        self.refs=LAYOUTS[layout]
        error=0.
        largest=0.
        nonzero=0
        for i in range(L):
            g,p=divmod(i,PAGES)
            n=self.sizes[p]
            w=self.tensor(i,'out.weight')[destination(g)]
            w[:,D-8:]=0
            for r in range(self.refs):
                total=np.sum(w[:,r:n:self.refs],axis=1,dtype=np.float64)
                w[:,D-self.refs+r]=-total.astype(F)
                error=max(error,float(abs(total+w[:,D-self.refs+r]).max()))
                largest=max(largest,float(abs(w[:,D-self.refs+r]).max()))
                nonzero+=int(np.count_nonzero(w[:,D-self.refs+r]))
        self.set_clock('zero')
        return dict(model_sha256=self.m.digest(),reference_rows=self.refs*L,
                    capacity=(D-self.refs)*PAGES,additional_output_fields=self.refs*L*32,
                    nonzero_reference_fields=nonzero,max_sum_residual=error,max_abs_reference=largest)

    def set_clock(self,mode):
        check(mode in MODES,'unknown perturbation')
        for i in range(L):
            b=self.tensor(i,'time.bias')
            b.fill(CLOCK)
            if mode=='zero':
                continue
            if mode=='fp16':
                b.fill(np.float32(np.float16(CLOCK)))
            elif mode=='page':
                b+=DRIFT*(1-2*(i%2))
            elif mode=='phase':
                b[::2]+=DRIFT
                b[1::2]-=DRIFT
            elif mode=='random':
                b+=self.noise[i]
            elif mode=='aligned':
                g,p=divmod(i,PAGES)
                n=self.sizes[p]
                w=self.tensor(i,'out.weight')[destination(g).start,:n]
                b[:n]+=DRIFT*np.sign(w)
            elif mode.startswith('plus'):
                b+=np.float32(2**-int(mode[4:]))
            elif mode.startswith('minus'):
                b-=np.float32(2**-int(mode[5:]))
            else:
                raise ValueError('unknown clock')
