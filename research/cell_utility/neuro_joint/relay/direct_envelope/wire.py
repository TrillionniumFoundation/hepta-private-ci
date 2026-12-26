"""Same ordered envelope for four-message proposals and optional observed state replies."""
from struct import Struct

from ..direct_line.wire import Ledger,PART,wire_plan
from ..direct_shards.wire import COUNT,body,frame
from ..model import check
from ..transport.frames import HEADER


OFFER,REPLY = 80,81
STATUS = Struct("<fB")
SEEN = Struct("<B")
MODES = ("offer","observed")


def plan(cap):
    prior = wire_plan(8,8,True,cap)
    base = prior["setup"]
    offer = prior["step"]-7*(2*HEADER.size+8)
    observed = offer+7*(HEADER.size+SEEN.size)
    result = dict(cap=cap,setup=base)
    for label,cost in (("prior",prior["step"]),("offer",offer),("observed",observed)):
        result[label] = dict(rounds=max(0,(cap-base)//cost),step=cost)
    return result


def status(receipts,take,seq):
    check(set(receipts)<=set(range(1,8)),"owner")
    for node,msg in receipts.items():
        v, = SEEN.unpack(body(msg,REPLY,node,1,seq=seq))
        check(v==int(take),"receipt mismatch")
    return len(receipts)==7


def masks(take,seq):
    packets = {i:frame(REPLY,i,1,SEEN.pack(take),seq=seq) for i in range(1,8)}
    confirmed = 0
    for available in range(128):
        received = {i:v for i,v in packets.items() if (available>>(i-1))&1}
        ok = status(received,take,seq)
        check(ok==(available==127),"missing acknowledgment")
        confirmed += int(ok)
    return confirmed,128-confirmed


class Meter(Ledger):
    def __init__(self,limits,own):
        super().__init__(limits)
        self.counts = {0:own}

    def transfer(self,op,node,raw,seq=0):
        msg = super().transfer(op,node,raw,seq)
        if op==PART:
            self.counts[node] = COUNT.unpack(msg)[0]
        return msg


class Paired(Meter):
    """Serialize the complete shared prefix on two ledgers and charge observed replies only there."""

    def __init__(self,limits,own):
        super().__init__(limits,own)
        self.observed = Meter(limits,own)
        self.quadratics = {}

    def fork(self):
        branch = Paired(self.plan,self.counts[0])
        for a,b in ((self,branch),(self.observed,branch.observed)):
            b.costs.update(a.costs)
            b.counts.update(a.counts)
        return branch

    def transfer(self,op,node,raw,seq=0):
        from ..direct_line.wire import LINE,QUAD
        msg = super().transfer(op,node,raw,seq)
        if seq<=self.plan["observed"]["rounds"]:
            check(self.observed.transfer(op,node,raw,seq)==msg,"shared transmission")
        if op==QUAD:
            check((seq,node) not in self.quadratics,"duplicate statistic")
            self.quadratics[seq,node] = LINE.unpack(msg)
        return msg

    def receipt(self,seq):
        current = {}
        for name,link in (("offer",self),("observed",self.observed)):
            n = min(seq,self.plan[name]["rounds"])
            size = self.plan["setup"]+n*self.plan[name]["step"]
            check(sum(link.costs.values())==size<=self.plan["cap"],"frame total")
            current[name] = size
        return current
