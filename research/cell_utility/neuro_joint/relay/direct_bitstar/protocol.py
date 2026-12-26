"""A prebuilt, fixed roster with a single active hub per wave."""
from dataclasses import dataclass
from struct import Struct

from ..direct_bids.bids import FIXED
from ..direct_bitpack.codec import BASE,CAP,TAIL,TYPE
from ..direct_history.wire import ACK
from ..direct_process.protocol import BITS,COST,LENGTHS,STEPS,Link
from ..direct_rotate.schedule import EXTRA,SWITCH,next_root
from ..direct_schur.project import INSTALL
from ..direct_shards.wire import frame
from ..direct_stream.protocol import WAVES
from ..model import check
from ..transport.frames import HEADER,receive


ARMS = (("fixed","hia"),("cycle","hia"),("price","hia"),("cycle","c"))
TIMES = ("connect","append","price","signal","encode","collect","decode","policy","direction",
         "layout","project","reply","solve","install","edit","receipt","cpu","price_cpu","native")
CLOCK = Struct("<"+"Q"*(len(TIMES)+len(COST)))
OPS = ((TYPE,),*STEPS[1:])
FULL_FIXED = sum(FIXED.values())+EXTRA
MINIMUM = BASE+TAIL+3
LIMIT = BASE+TAIL+CAP
STATE = Struct("<BBII")


@dataclass(frozen=True)
class Position:
    root: int
    mask: int = 0
    balance: int = 0
    virtual: int = 0

    def emit(self):
        return STATE.pack(self.root,self.mask,self.balance,self.virtual)

    def notice(self):
        return SWITCH.pack(self.root,self.balance,self.virtual)


def announced(previous,policy,seq,raw):
    r,b,v = SWITCH.unpack(raw)
    active = previous.root
    mask = previous.mask | 1<<active
    check(r<8 and b>=v and policy in ("fixed","cycle","price") and 1<=seq<=WAVES,"notice")
    if policy=="fixed" or seq==WAVES:
        check(r==active,"stable role")
    else:
        check(mask>>r&1==0,"repeat root")
        if policy=="cycle":
            check(r==next_root("cycle",active,mask,(),(),()),"cycle")
    return Position(r,mask,b,v)


def plan(previous,policy,seq,credits,lengths):
    check(len(credits)==len(lengths)==8 and all(MINIMUM<=u<=LIMIT and u<=c<1<<32
          for c,u in zip(credits,lengths,strict=True)),"opening not prepaid")
    r = previous.root
    sums = [sum(credits)-c for c in credits]
    fees = [sum(lengths)-u+FULL_FIXED for u in lengths]
    margins = [x-y for x,y in zip(sums,fees,strict=True)]
    b = previous.balance+margins[r]
    v = previous.virtual+min(sums)-max(fees)
    check(0<=v<=b<1<<32,"unfunded full exchange")
    mask = previous.mask | 1<<r
    nxt = r if seq==WAVES else next_root(policy,r,mask,margins,(),())
    result = Position(nxt,mask,b,v)
    check(announced(previous,policy,seq,result.notice())==result,"successor")
    return result,fees[r]


class Channel(Link):
    """The socket fixes peer identity, the 1..7 node field numbers current star slots."""
    def mark(self,kind,n,raw):
        step = len(self.lengths)
        check(step<len(OPS) and kind in OPS[step],"step order")
        if step==0:
            check(1<=n<=512 and MINIMUM<=HEADER.size+len(raw)<=LIMIT,"summary dimensions")
        else:
            check(n==1 and len(raw)==LENGTHS[step]+(SWITCH.size if kind==INSTALL else 0),"length")
        if kind==INSTALL:
            self.successor = raw[-SWITCH.size]
            check(self.successor<8,"next root")
        if kind==ACK:
            check(raw==bytes([self.successor]),"installation successor")
        blob = frame(kind,self.node,n,raw,bits=BITS[step],seq=self.seq)
        self.log.update(blob)
        self.lengths.append(len(blob))
        return blob

    def take(self):
        step = len(self.lengths)
        check(step<len(OPS) and self.root==(step%2==0),"receive direction")
        _,_,kind,n,raw = receive(self.sock,self.node,version=self.version,seq=self.seq,kinds=OPS[step])
        return self.mark(kind,n,raw)
