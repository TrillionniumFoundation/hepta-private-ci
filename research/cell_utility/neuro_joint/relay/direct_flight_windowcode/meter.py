"""Exercise complete old and current frames on the same final publications."""
from collections import Counter
from ..direct_flight.simulator import check
from ..direct_flight.run import elapsed,tick
from ..direct_flight_deadline.retire import Broker
from ..direct_flight_finalize.end import Final,KEYS
from ..direct_flight_mesh.model import INF
from ..direct_flight_meter.codec import SUPPORT
from .codec import old_frame,previous,frame,decode,available

MODES = ("broadcast","buyer")


class Capture(Broker):
    def __init__(self,local,key,meter):
        super().__init__(local,key)
        self.meter = meter

    def merge(self,t,proposals):
        public,forward = super().merge(t,proposals)
        due = self.next_window
        final = {k:v for k,v in public.items() if k in due}
        for i in range(1,8):
            pieces,answers,full = proposals[i]
            self.meter.collect(t,True,pieces,answers,full,self.meter.up[i],due)
            known = answers|full
            targets = self.meter.targets
            send = {k:v for k,v in final.items() if known.get(k,INF)>v and
                    (not targets or i==targets[k] or self.owners[k]>>i&1)}
            self.meter.collect(t,False,forward[i],{},send,self.meter.down[i],due)
        return public,forward


class Meter(Final):
    def __init__(self,edges,key,mode):
        super().__init__(edges,key,mode)
        self.root = Capture(self.local,key,self)
        self.archive = Counter()
        self.clock = Counter()

    def collect(self,t,up,parts,answers,full,mask,due):
        support = len(SUPPORT.encode(t,mask))
        self.archive["support"] += support
        if not t%12:
            check(not parts and not answers and not full,"terminal")
            return
        reference = (tuple(sorted(parts)),answers,full,mask)
        for kind in (("new","old") if self.reverse else ("old","new")):
            start = tick()
            if kind=="old":
                wire,_ = old_frame(t,self.local.edges,True,up,parts,answers,full,mask)
            else:
                wire = frame(t,self.local.edges,up,parts,answers,full,mask,due)
            w,c = elapsed(start)
            self.clock[kind+"_encode_wall"] += w
            self.clock[kind+"_encode_cpu"] += c
            start = tick()
            if kind=="old":
                decoded = previous(t,self.local.edges,True,up,wire)
            else:
                decoded = decode(t,self.local.edges,up,wire,due)
            w,c = elapsed(start)
            self.clock[kind+"_decode_wall"] += w
            self.clock[kind+"_decode_cpu"] += c
            check(reference==decoded,"packet equality")
            self.archive[kind] += len(wire)-support
            self.archive[kind+("_up" if up else "_down")] += len(wire)-support
        self.archive["frames"] += 1
        self.archive["quotes"] += len(full)
        self.archive["occupied"] += bool(full)
        self.archive["single"] += len(full)==1
        self.archive["wide"] += any(not available(k,v) for k,v in full.items())
        self.archive["mixed"] += bool(full and (parts or answers))

    def step(self,t,orders,books,root,up,down,reverse):
        self.up,self.down,self.reverse = up,down,reverse
        super().step(t,orders,books,root,up,down,reverse)

    def record(self,events):
        old = self.extract(events)
        check(self.archive["old"]==sum(self.price_bytes)==old[1]-self.control,"legacy bill")
        saved = self.archive["old"]-self.archive["new"]
        check(saved>=0,"nonincrease")
        new = old.copy()
        new[1] -= saved
        return dict(old=old,record=new,saved=saved,fields=dict(self.archive))
