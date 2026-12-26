"""Causal lookup on demand at the sending and receiving endpoints."""
from io import BytesIO
from sys import getsizeof
from ..direct_flight.simulator import check
from ..direct_flight.run import tick,elapsed
from ..direct_flight_meter.codec import BASE,SUPPORT,narrow
from ..direct_flight_windowcode.codec import catalogue,old_frame,previous,skip
from ..direct_flight_ordinal.table import Table,encode,unpack_small


class Linear:
    __slots__ = ("keys",)

    def __init__(self,due):
        self.keys = catalogue(due)

    @property
    def index(self):
        return self

    def __getitem__(self,k):
        return self.keys.index(k)

    def size(self):
        return getsizeof(self)+getsizeof(self.keys)


class Cache:
    __slots__ = ("t","due","current","factory","cold")

    def __init__(self,method):
        self.t,self.due,self.current = 0,None,None
        self.factory = Table if method=="index" else Linear
        self.cold = method=="cold"

    def get(self,t,due):
        check(self.t<=t and 1<=t<=144 and t%12,"window")
        if t==self.t:
            check(self.due==due,"same context")
            if self.current is not None:
                return self.current
        self.t,self.due,self.current = t,due,None
        value = self.factory(due)
        if not self.cold:
            self.current = value
        return value


class Profile(Cache):
    def __init__(self,method):
        super().__init__(method)
        self.observed = []

    def get(self,t,due):
        hit = int(self.t==t and self.current is not None)
        start = tick()
        table = super().get(t,due)
        w,c = elapsed(start)
        self.observed.append([hit,w,c,table.size()])
        return table


def send(t,edges,up,parts,answers,full,mask,due,cache):
    check(1<=t<=144 and t%12,"active")
    if not parts and not answers:
        support = SUPPORT.encode(t,mask)
        return encode(full,cache.get(t,due))+support if full else support
    check(not answers.keys()&full.keys(),"distinct prices")
    original,n = old_frame(t,edges,True,up,parts,answers,{},mask)
    if not full:
        return original
    return original[:n]+encode(full,cache.get(t,due))+original[n:]


def read(t,edges,up,wire,due,cache):
    check(1<=t<=144 and t%12 and wire,"active")
    first = wire[0]
    if first<BASE:
        parser = BytesIO(wire)
        full = {}
    else:
        mark = skip(wire,up) if first>=BASE+4 else 0
        check(mark<len(wire),"header")
        if wire[mark]<BASE:
            return previous(t,edges,True,up,wire)
        full,n = unpack_small(wire[mark:],cache.get(t,due))
        check(mark+n<len(wire) and wire[mark+n]<BASE,"support")
        if mark:
            restored = wire[:mark]+narrow(full)+wire[mark+n:]
            return previous(t,edges,True,up,restored)
        parser = BytesIO(wire)
        parser.seek(n)
    mask,_ = SUPPORT.receive(t,parser.read)
    check(not parser.read(),"trailing")
    return (),{},full,mask
