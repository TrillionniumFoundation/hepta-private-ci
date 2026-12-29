"""Causal lexical state. Only observe() receives arrived bytes. Queries do not update."""
from collections import Counter
import math
import re
import sys
import numpy as np
from grammar import HERE,NUMBER,DEPTH,DIGITS,need,project,digest
sys.path.insert(0,str(HERE.parent/'causal_crosslex_20261229'))
from crosslex import Counts,ppm

ARMS=('mix','struct','static','ppm_c','ppm_d','direct_mix','escape','half')
TUNED=(.96,.60,.96,.90)
MATCH=re.compile(rb'(?<![a-zA-Z_"])([vbf])([0-9]*)$')
LITERAL=re.compile(rb'"value":(-?)([0-9]*)$')
FUNCTION=re.compile(rb'"function":"f([0-9]*)$')
VALUES={0:24,1:20,2:7,3:4,4:10,5:3,6:3,7:3,8:9,9:2,10:7,16:5,32:5,44:2,
        48:3,57:2,64:3,128:4,255:3,256:3,512:2,1024:3,4096:2,4294967295:4}


def load():
    mapping,table,physical,head,receipt=project()
    saved=np.concatenate([np.load(HERE/'weights'/f'rows{k:03}.npy',allow_pickle=False)
                          for k in range(0,256,32)])
    need(saved.dtype==np.float32 and np.array_equal(saved,head) and
         digest(saved)==receipt['head'],'head identity')
    return (mapping,table,physical,table.max(axis=1)>.90),receipt


def numeric(raw):
    line=raw.rsplit(b'\n',1)[-1]
    literal=LITERAL.search(line)
    if literal:return 'n',literal.group(2),False
    fn=FUNCTION.search(line)
    if fn:return 'f',fn.group(1),False
    match=MATCH.search(line)
    if not match:return None
    k=match.group(1).decode('ascii')
    before=line[:match.start()]
    if k=='b' and not before.endswith((b'jump ',b'block ',b'entry(',b' ')):return None
    if k=='f' and not before.endswith(b'fn '):return None
    isdef=before in (b'  ',b'block ',b'fn ') or (k=='v' and before.startswith((b'block ',b'fn ')))
    return k,match.group(2),isdef


class State:
    def __init__(self,prefix,model):
        need(type(prefix) is bytes and len(prefix)==64,'64 support bytes')
        self.mapping,self.direct,self.physical,self.high=model
        self.memory=Counts()
        self.memory.feed(prefix)
        self.raw=b''
        self.normal=b''
        self.recent={k:[] for k in 'vbfn'}
        self.last_definition={}
        self.number=None

    def observe(self,byte):
        need(type(byte) is int and 0<=byte<256 and len(self.raw)<321,'common byte')
        self.memory.append(self.raw[-5:],byte)
        if self.number and not 48<=byte<=57:
            kind,field,dcl=self.number
            if field and len(field)<=12:
                val=int(field)
                self.recent[kind].append(val)
                if dcl or (kind=='v' and byte==58):self.last_definition[kind]=val
        self.raw+=bytes([byte])
        self.number=numeric(self.raw)
        if self.number and 48<=byte<=57:
            if self.normal[-1:]!=b'#':self.normal+=bytes([NUMBER])
        else:self.normal+=bytes([byte])
        self.normal=self.normal[-DEPTH:]

    def decimal(self):
        # Weighted copies, successive declarations and neighboring source operands.
        kind,digits,definition=self.number
        recent=self.recent[kind][-30:]
        candidates=Counter()
        if kind=='n':candidates.update(VALUES)
        if recent:
            last=recent[-1]
            for j,val in enumerate(reversed(recent)):
                candidates[val]+=2/(1+j*.12)
            for n,w in [(1,9),(-1,5),(-2,3),(0,3),(2,3)]:
                if last+n>=0:candidates[last+n]+=w
            if self.raw[:-len(digits) if digits else None].endswith(b',v'):
                candidates[last+1]+=38
        elif kind!='n':
            candidates.update({0:4,1:4,2:3,3:3,4:3,5:2,6:2,7:2,8:2,9:1})
        if definition and kind in self.last_definition:
            base=self.last_definition[kind]
            candidates[base+1]+=240
            for n in range(2,10):candidates[base+n]+=5
        k=len(digits)
        tails=np.zeros(11)
        for val,weight in candidates.items():
            name=str(val).encode()
            if name.startswith(digits):
                tails[name[k]-48 if len(name)>k else 10]+=weight
        width=1 if not recent else len(str(recent[-1]))
        stop=0 if not k else .02 if k<width else .88 if k==width else .80
        if kind=='n' and k:stop=.55
        alt=np.full(10,.1) if k else DIGITS
        fallback=3.+tails.sum()*(.09 if definition else .22)
        tails[:10]+=fallback*(1-stop)*alt
        tails[10]+=fallback*stop
        tails/=tails.sum()
        return tails

    def query(self,*,initial=False):
        need(1<=len(self.raw)<=320,'visible context')
        ctx=self.normal
        while ctx not in self.mapping:ctx=ctx[1:]
        slot=self.mapping[ctx]
        kind=self.number
        numeric=self.decimal() if kind else None
        weight=.76 if len(ctx)>=2 else .38
        if kind:weight=.72
        if not initial:
            group=0 if kind else 1 if len(ctx)<2 else 2 if self.high[slot] else 3
            weight=TUNED[group]
        return Forecast(self.physical[slot],self.direct[slot],numeric,weight,
                        self.memory.context(self.raw[-5:]))


class Forecast:
    """A point-in-time view. Query before revealing the next byte."""
    def __init__(self,physical,direct,numeric,weight,contexts):
        self.physical=physical
        self.direct=direct
        self.numeric=numeric
        self.alpha=weight
        self.contexts=tuple(dict(row) for row in contexts)

    def _struct(self,base):
        if self.numeric is None:return base
        n=self.numeric
        result=base.copy()
        result*=.015+.985*n[10]/(1-base[48:58].sum())
        result[48:58]=.015*base[48:58]+.985*n[:10]
        return result/result.sum()

    def _point(self,base,y):
        if self.numeric is None:return float(base[y])
        if 48<=y<58:return .015*base[y]+.985*self.numeric[y-48]
        return base[y]*(.015+.985*self.numeric[10]/(1-base[48:58].sum()))

    def distribution(self):
        p=self._struct(self.physical)
        d=self._struct(self.direct)
        c,q=ppm(reversed(self.contexts))
        mix=.65*c+.35*q
        # Keep PPM-C allocations; replace the final uniform escape by the HIA prior.
        unseen=np.ones(256,bool)
        unseen[list(self.contexts[0])]=False
        esc=c.copy()
        if unseen.any():
            esc[unseen]=p[unseen]*(c[unseen].sum()/p[unseen].sum())
        a=self.alpha
        return np.stack((a*p+(1-a)*mix,p,self.physical,c,q,a*d+(1-a)*mix,esc,.5*(p+mix)))

    def probability(self,y):
        # Target-only arithmetic. No distribution() call and no 256-wide expansion of a query.
        need(type(y) is int and 0<=y<256,'target byte')
        p=self._point(self.physical,y)
        d=self._point(self.direct,y)
        excluded=set()
        c=q=1.
        for row in reversed(self.contexts):
            active=row.keys()-excluded
            k=len(active)
            if k==0:continue
            n=sum(row[x] for x in active)
            excluded.update(active)
            if y in active:
                c*=row[y]/(n if len(excluded)==256 else n+k)
                q*=(2*row[y]-1)/(2*n-k if len(excluded)==256 else 2*n)
                esc=c
                break
            c*=k/(n+k)
            q*=k/(2*n)
        else:
            remain=256-len(excluded)
            # All observed order-zero bytes have already been allocated.
            assigned=math.fsum(self._point(self.physical,x) for x in excluded)
            esc=c*p/(1-assigned)
            c/=remain
            q/=remain
        a=self.alpha
        mix=.65*c+.35*q
        return np.asarray((a*p+(1-a)*mix,p,self.physical[y],c,q,
                           a*d+(1-a)*mix,esc,.5*(p+mix)))
