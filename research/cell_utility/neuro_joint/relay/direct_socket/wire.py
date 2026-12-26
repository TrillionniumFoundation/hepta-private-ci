"""Single-owner stream accounting and an independent canonical payload transcript."""
from collections import Counter
from hashlib import sha256
from struct import Struct

from ..direct_line.wire import (ANCHOR,BOUND,DELTA,GRAD,INIT,LINE,PART,PROPOSE,
                                QUAD,SCALAR,STEP,TAKE,TOTAL,width,wire_plan)
from ..direct_shards.wire import COUNT,frame
from ..model import check
from ..transport.frames import HEADER,receive,transmit


ACK = 60
TRAIN,COMMITTED,DUMP,PROOF = range(80,84)
METHODS = ("integer","inline","c")
REPEATS = 3
CONFIG = Struct("<BI")
TERMINAL = 7*(HEADER.size+1)
WIDTH = width(8)
SIZES = {PART:COUNT.size,TOTAL:COUNT.size,INIT:2*WIDTH,ANCHOR:WIDTH,GRAD:WIDTH,PROPOSE:WIDTH,
         QUAD:LINE.size,STEP:SCALAR.size,DELTA:BOUND.size,TAKE:1,ACK:1}
ORDER = tuple(SIZES)
UP = (PART,INIT,GRAD,QUAD,DELTA,ACK)
BILL = Struct("<"+"I"*len(SIZES))


def plan(cap):
    legacy = wire_plan(8,8,True,cap)
    count = legacy["rounds"]
    base = legacy["setup"]+count*legacy["step"]
    check(1<=count<=5 and base+TERMINAL<=cap,"reserve receipts")
    return count,base


def receipt(raw,decision):
    check(raw==bytes([decision]),"unconfirmed")


class Transcript:
    def __init__(self,node):
        self.node = node
        self.cost = Counter()
        self.digest = sha256()

    def mark(self,op,seq,raw):
        check(len(raw)==SIZES[op],"payload length")
        # The live version is checked by receive, then erased only for comparison across runs.
        normalized = frame(op,self.node,1,raw,seq=seq)
        self.digest.update(normalized)
        self.cost[op] += len(normalized)
        return len(normalized)

    def export(self):
        return BILL.pack(*(self.cost[k] for k in ORDER))+self.digest.digest()


class Peer(Transcript):
    def __init__(self,link,node,version,root):
        super().__init__(node)
        self.link,self.version,self.root = link,version,root

    def send(self,op,seq,raw):
        check(self.root!=(op in UP),"send direction")
        size = self.mark(op,seq,raw)
        check(transmit(self.link,self.version,seq,op,self.node,1,raw)==size,"transmitted length")

    def take(self,op,seq):
        check(self.root==(op in UP),"receive direction")
        *_,raw = receive(self.link,self.node,version=self.version,seq=seq,kinds=(op,),n=1)
        self.mark(op,seq,raw)
        return raw
