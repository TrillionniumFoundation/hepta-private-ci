"""Each process owns its pending prices, eligibility and public accounting."""
from dataclasses import replace
from ..direct_flight.simulator import check
from ..direct_flight_carry.codec import SUPPORT,BASE,prefix,entries
from ..direct_flight_meter.codec import eligible,narrow,read16
from ..direct_flight_meter.counter import Meter
from ..direct_flight_witness.price import INF
from ..direct_flight_ipc.market import Local,Root
from ..direct_flight_ipc.channel import after
from ..direct_flight_join.link import Joined


class Scheduled(Local):
    def __init__(self,i,work,arm,width,phase):
        # Delegate buyer logic without allowing the old seller rule to act.
        super().__init__(i,replace(work,proposals={}),arm)
        self.offers,self.width,self.phase = work.proposals,width,phase
        self.meter = Meter(2+width//8)
        self.journal = []
        self.allowed = set()

    def prepare(self,t):
        request,bids = super().prepare(t)
        check(not bids,"no host seller shortcut")
        if not t % 12 or self.arm == "none":
            self.allowed = set()
            return request,{}
        if t % 12 == 1:
            self.pending = {}
        self.allowed = self.meter.begin(t,self.phase)
        for k,v in self.offers.get(t,{}).items():
            if eligible(self.width,v) and v < self.public.get(k,INF):
                self.pending[k] = v
        choices = [k for k,v in self.pending.items() if v < self.public.get(k,INF)]
        if self.i in self.allowed and choices:
            slot = min(choices)
            bids = {slot:self.pending[slot]}
        self.registered[t] = bids.copy()
        return request,bids

    def install(self,t,bids,reply):
        old = self.public.copy()
        super().install(t,bids,reply)
        if not t % 12 or self.arm == "none":
            return
        count = sum(old.get(k) != v for k,v in self.public.items())
        mask = sum(1 << i for i in self.allowed)
        charge = self.meter.finish(t,count)
        self.journal.append([count,mask,7*self.meter.c*len(self.allowed),charge,self.meter.balance])


class MeterRoot(Root):
    def store(self,seq,bids):
        for i,row in enumerate(bids):
            check(not row or i in self.local.allowed and len(row)==1, "unallocated bid")
        super().store(seq,bids)


class MeterLane(Joined):
    def __init__(self, stream,local,remote,merged,width):
        super().__init__(stream,local,remote,merged)
        self.width = width

    def announce(self,seq,mask,bids):
        if seq == 144 and not self.local:
            self.mark("reply_start")
            self.append = self.merged
        check(not bids or seq % 12,"expired")
        prices = narrow(bids) if self.width == 16 else prefix(bids)
        packet = prices+SUPPORT.encode(seq,mask)
        self.ledger.propose(seq)
        self.write("support",packet)
        self.price += len(prices)

    def install(self,seq,head):
        if head[0] >= BASE:
            check(seq % 12,"expired")
            bids = read16(head[0],self.read) if self.width == 16 else entries(head[0],self.read)[0]
            read = self.read
        else:
            bids = {}
            read = after(self.read,head)
        mask,_ = SUPPORT.receive(seq,read)
        self.ledger.accept(seq)
        if seq == 144 and self.local:
            self.mark("reply_read")
        return mask,bids
