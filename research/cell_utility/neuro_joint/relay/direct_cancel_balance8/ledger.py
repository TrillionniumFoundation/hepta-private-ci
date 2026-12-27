"""A pathwise cash requirement for fixed tariffs and fixed settlement rules."""
from hashlib import sha256
from ..direct_repeated.study import check
from ..direct_cancel_shift8.score import UNIT,READ,BYTE
from .clearing import (CELLS,DEGREE,FEES,WIRE,Clearing,exchange,split)


BASES = ("service","local","calendar")
SCHEDULES = ("never","close","every32","every8")
CENSUS = 2000+3320
LIMIT = 2*UNIT
ZERO = [0]*8


def should_post(method,round_number,count):
    if method=="never":
        return False
    if round_number==count:
        return True
    if method=="close":
        return False
    return round_number%(8 if method=="every8" else 32)==0


class Prefix:
    def __init__(self):
        self.values = list(ZERO)
        self.worst = list(ZERO)
        self.reserve = list(ZERO)
        self.cover = list(ZERO)
        self.pool = 0
        self.first = [None]*8
        self.peak = 0
        self.calls = 0
        self.book = Clearing()
        self.digest = sha256()

    def checkpoint(self,label):
        self.pool = max(self.pool,-sum(self.values))
        for i,(v,w) in enumerate(zip(self.values,self.worst,strict=True)):
            check(v>=w,"schedule floor")
            if v<0 and self.first[i] is None:
                self.first[i] = label
            self.reserve[i] = max(self.reserve[i],-v)
            self.cover[i] = max(self.cover[i],-w)

    def post(self,entries,label,floor=None):
        low = entries if floor is None else floor
        for i in CELLS:
            self.values[i] += entries[i]
            self.worst[i] += low[i]
        self.checkpoint(label)

    def redistribute(self,round_number):
        self.post([-v*BYTE for v in FEES],["fee",round_number])
        pending = exchange(self.values,self.calls+1)
        self.values = self.book.post(self.values,pending)
        self.worst = split(sum(self.worst))
        self.calls += 1
        self.digest.update(bytes.fromhex(pending.frames))
        self.peak = max(self.peak,pending.peak)
        self.checkpoint(["settled",round_number])

    def summary(self):
        support = sum(max(0,-v) for v in self.values)
        required = sum(self.reserve)
        safe = sum(self.cover)
        total = sum(self.values)
        check(max(0,-total)<=support<=required and self.pool<=required<=safe,"bounds")
        return dict(final=self.values,total=total,needed=self.reserve,conservative=self.cover,
                    first_negative=self.first,pooled=self.pool,realized=required,safe=safe,
                    harms=sum(v<0 for v in self.values),topup=support,
                    min_external=max(0,-total),positive=sum(max(0,v) for v in self.values),
                    messages=14*self.calls,extra=WIRE*self.calls,peak=self.peak,
                    commitment=self.digest.hexdigest())


def path(rounds,base,schedule):
    check(base in BASES and schedule in SCHEDULES,"rule")
    journal = Prefix()
    if base!="local":
        check(CENSUS*READ%8==0,"shares")
        journal.post([-(CENSUS*READ//8+46*BYTE)]*8,["pilot",0])
    for r,offers in enumerate(rounds,1):
        if base!="local":
            journal.post([-READ if v is not None else 0 for v in offers],["purchase",r])
        actual,low = list(ZERO),list(ZERO)
        for i,v in enumerate(offers):
            if v is not None:
                check(len(v)==3 and all(0<=k<=LIMIT for k in v),"loss")
                primary,local,calendar = v
                other = dict(local=local,calendar=calendar,service=LIMIT)[base]
                actual[i] = other-primary
                low[i] = 0 if base=="service" else -LIMIT
        journal.post(actual,["outcome",r],low)
        if r%8==0:
            journal.post([-46*k*BYTE for k in DEGREE],["exchange",r])
        if should_post(schedule,r,len(rounds)):
            journal.redistribute(r)
    return journal.summary()


def separate(items):
    total = sum(v["total"] for v in items)
    return dict(total=total,harms=sum(v["harms"] for v in items),
                topup=sum(v["topup"] for v in items),
                min_external=sum(v["min_external"] for v in items),
                feasible=all(v["harms"]==0 for v in items),
                positive=sum(v["positive"] for v in items),
                extra=sum(v["extra"] for v in items),
                realized=sum(v["realized"] for v in items),
                pooled=sum(v["pooled"] for v in items),safe=sum(v["safe"] for v in items))
