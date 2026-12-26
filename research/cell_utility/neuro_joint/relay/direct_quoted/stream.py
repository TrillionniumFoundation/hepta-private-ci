"""Normalize the repeated count for comparison and retain its replacement separately."""
from struct import Struct

from ..direct_bids.bids import DECISION,PRIMARY,RESPONSE,account,eligible,read
from ..direct_process.protocol import Link
from ..direct_schur.project import DIRECTION
from ..direct_shards.wire import COUNT,frame
from ..model import check
from ..transport.frames import HEADER,receive,transmit


ARMS = (("client","inline"),("peer","c"),("peer","inline"),("client","c"))
EXTRA = Struct("<QQI")
ROOT = Struct("<10I")


class Declined(ValueError):
    """No projected model may be committed on a refused wave."""


def admit(links,before):
    record = account(PRIMARY,before,[ch.offer for ch in links])
    if record["take"]:
        return record
    paid = sum(transmit(ch.sock,ch.version,ch.seq,DECISION,ch.node,1,b"\x00") for ch in links)
    check(paid==7*RESPONSE==record["fees"]["decision"],"billed refusal")
    raise Declined(record)


class Quoted(Link):
    def __init__(self,sock,node,version,seq,root,credit=None):
        super().__init__(sock,node,version,seq,root)
        self.credit = credit
        self.offer = None

    def send(self,kind,raw,n=1):
        if not self.lengths:
            check(not self.root and COUNT.unpack_from(raw)==(n,),"fresh count")
            check(eligible(PRIMARY,self.credit,HEADER.size+len(raw)),"working reserve")
            raw = COUNT.pack(self.credit)+raw[COUNT.size:]
        return super().send(kind,raw,n)

    def take(self):
        if not self.root and len(self.lengths)==1:
            _,_,kind,n,raw = receive(self.sock,self.node,version=self.version,seq=self.seq,
                                     kinds=(DECISION,DIRECTION),n=1)
            if kind==DECISION:
                check(raw==b"\x00","denial")
                raise Declined("no direction")
            return self.mark(kind,n,raw)
        return super().take()

    def mark(self,kind,n,raw):
        if not self.lengths:
            packet = frame(kind,self.node,n,raw,bits=4,seq=self.seq)
            self.offer = read(PRIMARY,self.node,self.seq,packet)
            check(not self.offer.denied and (self.root or self.offer.credit==self.credit),"declaration")
            raw = self.offer.summary[HEADER.size:]
        return super().mark(kind,n,raw)


class Group:
    """Authorize the first direction only after inspecting all seven full openings."""
    def __init__(self,channels,before):
        self.channels,self.before = channels,before
        self.record = None

    def __iter__(self):
        yield from self.channels
        if self.record is None:
            check(all(len(ch.lengths)==1 for ch in self.channels),"initial openings only")
            self.record = admit(self.channels,self.before)

    def export(self):
        r = self.record
        check(r and r["take"] and not r["draw"],"complete")
        check(r["charged"]==sum(sum(ch.lengths) for ch in self.channels),"exact live debit")
        return ROOT.pack(*(ch.offer.credit for ch in self.channels),r["charged"],r["balance"],r["exposure"])
