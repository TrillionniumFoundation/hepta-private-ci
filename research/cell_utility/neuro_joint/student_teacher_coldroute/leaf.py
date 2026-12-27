"""A single policy receives exactly the selected packets and its own request keys."""
from collections import Counter
from struct import pack,unpack,iter_unpack

from .routes import valid,SIZES


class Selector:
    """The decision input is a cold-prefix counter, independent of current labels."""
    def __init__(self,arms,mode,threshold,*,consent=False,bind=False):
        self.arms=tuple(arms)
        self.mode=mode
        self.threshold=threshold
        valid(mode in ("short","long","count") and threshold<255 and len(arms)<=2)
        self.progress=0
        self.ready=False
        self.choice=None
        self.consent=consent
        self.bind=bind

    def observe(self,ready):
        valid(ready in (b"\x00",b"\x01") and not self.ready)
        if ready==b"\x00":
            if self.mode!="count":
                self.progress=min(self.threshold+1,self.progress+1)
            return None
        self.ready=True
        if not self.consent or not self.arms:
            return None
        index=0
        if len(self.arms)==2:
            low=self.progress<=self.threshold
            index=int(low if self.mode!="short" else not low)
        code=self.arms[index]
        if code%12>=4 and not self.bind:
            return None
        self.choice=code
        return pack("<H",code//12)

    def cold_query(self):
        valid(not self.ready)
        if self.mode=="count":
            self.progress=min(self.threshold+1,self.progress+1)


class Leaf:
    def __init__(self,code,*,consent=False,bind=False):
        valid(consent and (code%12<4 or bind) and 0<=code<len(SIZES)*12)
        self.quota=SIZES[code//12]
        self.kind=(code%12)//2
        self.price=bool(code&1)
        self.index=self.kind>=2
        self.trained=set()
        self.old={}
        self.weights={}
        self.updates=0
        self.opened=False

    def accept(self,payload):
        valid(not self.opened)
        valid(len(payload)==1+sum(self.quota)*5 and payload[0]==sum(self.quota))
        counts=[0]*3
        self.votes=Counter()
        self.cache={}
        self.pending=[]
        batch=set()
        for serial,yes,h in iter_unpack("<HBH",payload[1:]):
            lane=serial>>14
            valid(lane<3 and serial not in batch and yes<2 and h<1440)
            counts[lane]+=1
            batch.add(serial)
            if self.index and serial in self.old:
                valid(self.old[serial][0][0]==h)
        valid(tuple(counts)==self.quota)
        for serial,yes,h in iter_unpack("<HBH",payload[1:]):
            self.votes[h,serial>>14,yes]+=1
            if self.kind==0 or serial in self.trained:
                continue
            self.trained.add(serial)
            labels=[(h,)] if self.kind in (1,4,5) else []
            labels.extend(self.old.get(serial,()))
            for key in labels:
                pair=self.weights.setdefault(key,[0,0])
                pair[0]+=yes
                pair[1]+=1-yes
                valid(max(pair)<65536)
                self.updates+=1
        self.opened=True

    def proposal(self,key):
        valid(self.opened)
        h,=unpack("<H",key)
        valid(h<1440)
        if self.index:
            self.pending.append(h)
        if h not in self.cache:
            digits=tuple(self.votes[h,t,y] for t in range(3) for y in (1,0))
            positive=sum(digits[::2])
            negative=sum(digits[1::2])
            pooled=(h,positive,negative)
            split=(h,*digits)
            options=((),(),(pooled,),(split,),(pooled,),(split,pooled))[self.kind]
            choices=options+(((h,),) if self.kind in (1,4,5) else ())
            counts=(positive,negative) if self.kind==0 else next(
                (self.weights[key] for key in choices if key in self.weights),(0,0))
            up,down=counts
            decision=4*up>down if self.price else up>0 and down==0
            self.cache[h]=(decision,options)
        return bytes([self.cache[h][0]])

    def finish(self,pending):
        valid(self.opened and (self.index or not pending))
        valid(len(pending)==2*len(self.pending))
        for (serial,),h in zip(iter_unpack("<H",pending),self.pending,strict=True):
            valid(serial not in self.old and h in self.cache and serial<49152)
            self.old[serial]=self.cache[h][1]
        self.cache=self.votes=self.pending=None
        self.opened=False

    def footprint(self):
        valid(not self.opened)
        # Exact representation count under the published packed layout.
        keys=sum({1:6,3:7,7:9}[len(key)] for key in self.weights)
        history=len(self.old)*(7 if self.kind in (3,5) else 5)
        return [self.updates,len(self.trained)+len(self.old),6144*int(self.kind>0)+keys+history]
