"""Local serialized reference for approved observations. No external effects or disk writes."""
from collections import Counter
from threading import Lock,Event
from ..data import require
from host.replies.memory import LIMIT,BOS,END,CONTEXT,MASK


def project(text):
    require(type(text) is str and 0<len(text)<=LIMIT,"size")
    payload = text.encode('utf8')
    require(len(payload)<=LIMIT,"bytes")
    h = sum(BOS<<(9*j) for j in range(5))
    row = Counter()
    for y in (*payload,END):
        key = h<<9|y
        row[key] += 1
        h = key&CONTEXT
    return dict(row)


def check_id(k):
    require(type(k) is bytes and len(k)==32,"opaque key")


def adjust(levels,masses,supports,key,amount):
    """Precondition: the caller owns a validated signed top-order change."""
    require(type(amount) is int and amount and levels[5].get(key,0)+amount>=0,"amount")
    y = key&511
    for j in range(5,-1,-1):
        layer = levels[j]
        h = key>>9
        before = layer.get(key,0)
        after = before+amount
        require(after>=0,"counter invariant")
        if after:
            layer[key] = after
        else:
            del layer[key]
        total = masses[j].get(h,0)+amount
        if total:
            masses[j][h] = total
        else:
            del masses[j][h]
        change = int(after>0)-int(before>0)
        if not change:
            break
        t = supports[j].get(h,0)+change
        if t:
            supports[j][h] = t
        else:
            del supports[j][h]
        if j:
            key = (h&MASK[j-1])<<9|y
            amount = change
    return 6-j


class State:
    """For a single trusted process with separate ephemeral per-source handles."""
    def __init__(self):
        self.count,self.mass,self.width = [[{} for _ in range(6)] for _ in range(3)]
        self._lock = Lock()
        self._sources = {}
        self._used = set()
        self._events = set()
        self._rev = 0

    def open(self,owner,*,approved=False):
        check_id(owner)
        with self._lock:
            require(approved is True and owner not in self._used,"enrollment")
            self._used.add(owner)
            permit = object()
            self._sources[owner] = (permit,{})
            self._rev += 1
            return permit

    def revision(self):
        with self._lock:
            return self._rev

    def _check(self,owner,permit,expected):
        check_id(owner)
        require(type(expected) is int and expected==self._rev and owner in self._sources and
                self._sources[owner][0] is permit,"expired")
        return self._sources[owner][1]

    def withdraw(self,owner,permit,expected):
        with self._lock:
            raw = self._check(owner,permit,expected)
            touched = sum(adjust(self.count,self.mass,self.width,k,-n) for k,n in raw.items())
            del self._sources[owner]
            self._rev += 1
            return touched

    def write(self,owner,permit,expected,event,load,*,accepted=False,cancelled=None):
        check_id(event)
        require(accepted is True and callable(load),"approval")
        def validate():
            raw = self._check(owner,permit,expected)
            require(event not in self._events and event!=owner,"repeated")
            require(cancelled is None or (type(cancelled) is Event and not cancelled.is_set()),"cancelled")
            return raw
        with self._lock:
            validate()
        delta = project(load())
        with self._lock:
            raw = validate()
            touched = 0
            for key,n in delta.items():
                touched += adjust(self.count,self.mass,self.width,key,n)
                raw[key] = raw.get(key,0)+n
            self._events.add(event)
            self._rev += 1
            return touched

    def _prob(self,key):
        y = key&511
        p = (256*self.count[0].get(y,0)+1)/(256*self.mass[0].get(0,0)+257)
        for j in range(1,6):
            h = (key>>9)&MASK[j]
            n = self.mass[j].get(h,0)
            if n:
                t = self.width[j][h]
                c = self.count[j].get(h<<9|y,0)
                p = (max(4*c-3,0)+3*t*p)/(4*n)
        return p
