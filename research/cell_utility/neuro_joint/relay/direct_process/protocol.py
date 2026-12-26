"""Ordered, versioned peer frames for a four-wave public benchmark."""
from hashlib import sha256
from struct import Struct
from time import perf_counter_ns

import numpy as np

from ..direct_history.wire import ACK,RAW,ZIPPED,encode,size,stats
from ..direct_lexical.wire import width
from ..direct_schur.exact import P,REPLY
from ..direct_schur.project import DIRECTION,INSTALL,SCALAR,TERMS
from ..direct_shards.wire import COUNT,frame
from ..direct_shrink.schedule import credits
from ..direct_stream.protocol import SCHEDULE
from ..model import check
from ..transport.frames import HEADER,receive,transmit


STEPS = ((RAW,ZIPPED),(DIRECTION,),(TERMS,),(INSTALL,),(ACK,))
BITS = (4,4,8,8,0)
NAMES = ("upload","direction","reply","final","ack")
LENGTHS = (None,width(4),REPLY.size,size(P,8)+SCALAR.size,1)
BILL = Struct("<5I32s")
COST = ("forward","backward","forward_fallback","backward_fallback","local_bytes")
TIMES = ("prefix","signal","upload","initial","direction","layout","project","reply","solve",
         "install","edit","receipt","training_cpu","native")
STATS = Struct("<"+"Q"*(len(COST)+len(TIMES)))


def admit(before,credit,upload):
    check(before>=0 and credit>=SCHEDULE and upload>0,"billing")
    request = SCHEDULE+upload+7*sum(HEADER.size+k for k in LENGTHS[1:])
    left = before+credit-request
    check(left>=0,"this benchmark requires an admitted update at every wave")
    return [credit,request,request,left,left,1,0,request,credit]


def schedule(blocks,seq,before):
    check(len(blocks)==8,"owners")
    start = perf_counter_ns()
    price = credits(blocks)[0]
    priced = perf_counter_ns()
    up = 0
    for node,(x,y,_) in enumerate(blocks[1:],1):
        h = stats(np.c_[np.ones(len(y)),x[:,:P-1]],y.astype(float))
        up += len(encode(h,len(y),node,seq)[0])+width(4)
    return admit(before,price,up),priced-start


class Link:
    def __init__(self,sock,node,version,seq,root):
        self.sock,self.node,self.root = sock,node,root
        self.version,self.seq = version,seq
        self.log = sha256()
        self.lengths = []

    def mark(self,kind,n,raw):
        step = len(self.lengths)
        check(step<len(STEPS) and kind in STEPS[step],"unexpected peer step")
        if step==0:
            check(1<=n<=512 and len(raw)>COUNT.size+width(4),"summary")
        else:
            check(n==1 and len(raw)==LENGTHS[step],"reply dimensions")
        if kind==ACK:
            check(raw==b"\x01","installation not confirmed")
        blob = frame(kind,self.node,n,raw,bits=BITS[step],seq=self.seq)
        self.log.update(blob)
        self.lengths.append(len(blob))
        return blob

    def send(self,kind,raw,n=1):
        check(self.root==(len(self.lengths)%2==1),"send direction")
        blob = self.mark(kind,n,raw)
        sent = transmit(self.sock,self.version,self.seq,kind,self.node,n,raw)
        check(sent==len(blob),"live header length")

    def take(self):
        step = len(self.lengths)
        check(step<len(STEPS) and self.root==(step%2==0),"receive direction")
        _,_,op,n,raw = receive(self.sock,self.node,version=self.version,seq=self.seq,kinds=STEPS[step])
        return self.mark(op,n,raw)

    def export(self):
        check(len(self.lengths)==len(STEPS),"unfinished peer exchange")
        return BILL.pack(*self.lengths,self.log.digest())
