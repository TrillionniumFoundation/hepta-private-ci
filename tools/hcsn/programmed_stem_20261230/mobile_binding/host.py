"""Offline simulated host. No predictions, classifications or corpus indices are read here."""
from hashlib import sha256
from random import Random
from struct import pack
from typing import NamedTuple

MAX_OPEN = 8000
OPEN = 1000
DEADLINE = 1100
SKEW = 2
TIMES = (1001,1002,1003)


def require(ok):
    if not ok:
        raise ValueError('invalid association fixture')


def tickets(n, seed, generation):
    """Fixed replay IDs are unique in one synthetic epoch and confer no authority."""
    require(0 < n <= MAX_OPEN and generation > 0)
    rng=Random(seed)
    ids=[rng.getrandbits(128).to_bytes(16,'big') for _ in range(4*n)]
    require(len(set(ids))==len(ids))
    return [(generation,ids[i],tuple(ids[i+1:i+4])) for i in range(0,4*n,4)]


class Event(NamedTuple):
    generation:int
    request:bytes
    mode:int
    handle:bytes
    tick:int
    payload:bytes

    def seal(self):
        header=pack('>Q16sB16sQ',self.generation,self.request,self.mode,self.handle,self.tick)
        return sha256(header+self.payload).digest()


class Request:
    """Single-threaded. The private host remembers the first sealed payload per callback."""
    def __init__(self, ticket):
        self.epoch,self.request,self.handles=ticket
        self.seals=[None]*3
        self.received=[None]*3
        self.clock=OPEN
        self.terminal=None

    def capture(self,mode,tick,payload):
        require(self.terminal is None and mode in range(3) and self.seals[mode] is None)
        require(type(payload) is bytes and len(payload)==1536)
        require(OPEN<=tick<DEADLINE)
        event=Event(self.epoch,self.request,mode,self.handles[mode],tick,payload)
        self.seals[mode]=event.seal()
        return event

    def check(self,now):
        if self.terminal is not None:
            return self.terminal
        if now<self.clock:
            self.terminal='clock'
        elif now>=DEADLINE:
            self.terminal='expired'
        self.clock=now
        return self.terminal

    def receive(self,event,now):
        status=self.check(now)
        if status:
            return status
        if event.generation!=self.epoch:
            return 'epoch'
        if event.request!=self.request:
            return 'request'
        m=event.mode
        if m not in range(3) or event.handle!=self.handles[m]:
            return 'handle'
        if self.received[m] is not None:
            return 'duplicate'
        if type(event.payload) is not bytes or len(event.payload)!=1536:
            return 'payload'
        if not OPEN<=event.tick<=now:
            return 'time'
        if self.seals[m]!=event.seal():
            return 'seal'
        self.received[m]=event
        return 'received'

    def revoke(self,now):
        if self.check(now) is None:
            self.terminal='revoked'
        return self.terminal

    def ready(self,now):
        status=self.check(now)
        if status:
            return status,None
        if None in self.received:
            return 'pending',None
        times=[e.tick for e in self.received]
        if max(times)-min(times)>SKEW:
            self.terminal='skew'
            return 'skew',None
        return 'ready',tuple(self.received)

    def release(self,now):
        # Recheck the live clock and cancellations after the synchronous numerical call.
        status,batch=self.ready(now)
        if status!='ready':
            return status,None
        self.terminal='closed'
        return 'released',batch


def collect(ticket,signals,ticks=TIMES):
    owner=Request(ticket)
    events=tuple(owner.capture(m,ticks[m],signals[m]) for m in range(3))
    return owner,events
