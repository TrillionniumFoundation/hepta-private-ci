"""A local 64-position scoring ledger with per-episode additive erasure."""
from functools import lru_cache

import numpy as np

import expert_prefix as e
from teachers import require
from host import LEARN,SHADOW
from stream_owner import opaque


K,H = 15,64
LIMIT = 9+4*H


def width(s,k=K):
    require(type(s) is int and 0<=s<=H and type(k) is int and 1<=k<=K,"rank range")
    return (((s+1)**k-s**k-1).bit_length()+7)//8


@lru_cache(None)
def offsets(s,k):
    return tuple((s+1)**k-s**i*(s+1)**(k-i) for i in range(k+1))


def rank(x,s):
    require(len(x)>0 and min(x)==0 and max(x)<=s,"canonical differences")
    j = x.index(0)
    value = 0
    for i,v in enumerate(x):
        if i!=j:
            value = value*(s if i<j else s+1)+v-int(i<j)
    return offsets(s,len(x))[j]+value


def unpack(v,s,k=K):
    pos = offsets(s,k)
    require(0<=v<pos[-1],"rank overflow")
    j = next(i for i in range(k) if v<pos[i+1])
    v -= pos[j]
    row = [0]*k
    for i in reversed(range(k)):
        if i!=j:
            v,digit = divmod(v,s if i<j else s+1)
            row[i] = digit+int(i<j)
    require(v==0,"unrank")
    return row


def encode(clock,banned,parts):
    require(0<=clock<=H and 0<=banned<1<<H,"clock")
    data = bytearray((clock,))
    data.extend(banned.to_bytes(8,"little"))
    spans = 0
    for slot,vector in sorted(parts.items()):
        require(type(slot) is int and 0<=slot<H and not (banned>>slot)&1,"active slot")
        require(len(vector)==K and min(vector)>=0 and all(type(v) is int for v in vector),"counts")
        floor = min(vector)
        y = [x-floor for x in vector]
        s = max(y)
        if s:
            spans += s
            data.extend((slot,s))
            data.extend(rank(y,s).to_bytes(width(s),"little"))
    require(spans<=clock and len(data)<=LIMIT,"ledger bound")
    return data


def decode(data):
    require(9<=len(data)<=LIMIT and data[0]<=H,"wire")
    time = data[0]
    blocked = int.from_bytes(data[1:9],"little")
    parts = {}
    i = 9
    last = -1
    cost = 0
    while i<len(data):
        require(i+2<=len(data),"record")
        slot,s = data[i],data[i+1]
        require(last<slot<H and not (blocked>>slot)&1 and 0<s<=time,"index")
        stop = i+2+width(s)
        require(stop<=len(data),"short code")
        x = unpack(int.from_bytes(data[i+2:stop],"little"),s)
        require(max(x)==s,"nonminimal spread")
        parts[slot] = x
        last,i = slot,stop
        cost += s
    require(cost<=time,"credit")
    return time,blocked,parts


def wipe(buf):
    buf[:] = bytes(len(buf))


def leader(prior,parts):
    scores = list(prior)
    for v in parts.values():
        for i,p in enumerate(v):
            scores[i] += p
    return scores.index(max(scores))


class Ledger:
    def __init__(self,prior):
        require(len(prior)==K and min(prior)>=0 and max(prior)<=16,"prior")
        self.prior = tuple(map(int,prior))
        self.data = encode(0,0,{})
        self.open = True

    def replace(self,new):
        wipe(self.data)
        self.data = new

    def view(self):
        require(self.open,"closed")
        return decode(self.data)

    def next(self,t,g):
        clock,banned,parts = self.view()
        require(type(t) is int and t==clock<H and type(g) is int and 0<=g<H,"slot or sequence")
        return None if (banned>>g)&1 else leader(self.prior,parts)

    def record(self,t,g,credit):
        chosen = self.next(t,g)
        clock,banned,parts = self.view()
        if chosen is None:
            require(credit is None,"withdrawn")
        else:
            require(len(credit)==K and all(type(v) is int and v in (0,1) for v in credit),"votes")
            old = parts.get(g,[0]*K)
            parts[g] = [a+b for a,b in zip(old,credit)]
        self.replace(encode(clock+1,banned,parts))

    def erase(self,g):
        require(type(g) is int and 0<=g<H,"slot")
        clock,banned,parts = self.view()
        parts.pop(g,None)
        self.replace(encode(clock,banned|(1<<g),parts))

    def close(self):
        wipe(self.data)
        self.open = False


class LocalWindow:
    """Controller-local simulation, never expose the object or database to the teacher."""
    def __init__(self,host,source,learn,shadow,role,heads,prior,*,approve_scoring=False):
        require(approve_scoring is True and type(role) is int and role in (0,1),"explicit scoring consent")
        classes = len(e.t.prefix.ACTIONS[host._store.domain])
        require(heads.shape==(K,2,65,classes) and heads.dtype==np.int64 and
                heads.min()>=-8*e.t.prefix.Q and heads.max()<=8*e.t.prefix.Q,"heads")
        self.host,self.role,self.classes = host,role,classes
        self.keys = opaque(source),opaque(learn),opaque(shadow)
        self.heads = heads.copy()
        self.heads.flags.writeable = False
        self.ledger = Ledger(prior)
        self.ticket = None
        self.inside = False
        self._checked(lambda:None)

    def close(self):
        if self.ticket is not None:
            wipe(self.ticket[2])
        self.ticket = None
        self.ledger.close()
        self.keys = None

    def _checked(self,request):
        if self.keys is None or self.inside:
            raise PermissionError("closed or nested")
        self.inside = True
        try:
            with self.host._transaction():
                source,learn,shadow = self.keys
                self.host._authorize(source,learn,LEARN)
                self.host._authorize(source,shadow,SHADOW)
                value = request()
            return value
        except BaseException:
            self.close()
            raise
        finally:
            self.inside = False

    def predict(self,t,g,read_prefix):
        def act():
            require(self.ticket is None,"pending")
            k = self.ledger.next(t,g)
            if k is None:
                self.ledger.record(t,g,None)
                return None
            x = read_prefix()
            require(type(x) is tuple and len(x)==64 and x[0]==self.role and
                    all(type(i) is int and i in (0,1) for i in x),"fixed prefix")
            labels = bytearray(e.read_head(x,self.heads,j) for j in range(K))
            self.ticket = t,g,labels
            return k,labels[k]
        return self._checked(act)

    def observe(self,t,g,read_label):
        def act():
            require(self.ticket is not None and self.ticket[:2]==(t,g),"sequence")
            label = read_label()
            require(type(label) is int and 0<=label<self.classes,"action")
            choices = self.ticket[2]
            self.ledger.record(t,g,[int(y==label) for y in choices])
            wipe(choices)
            self.ticket = None
        self._checked(act)

    def erase(self,g):
        def act():
            if self.ticket is not None:
                # Cancel the in-flight prediction. It is never learned from.
                wipe(self.ticket[2])
                self.ticket = None
            self.ledger.erase(g)
        self._checked(act)
