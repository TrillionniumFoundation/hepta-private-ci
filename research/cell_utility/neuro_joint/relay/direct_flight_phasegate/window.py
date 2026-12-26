"""Calendar cues are fixed before replay. Tool verification is on demand."""
from math import factorial
from ..direct_flight.simulator import check,digest
from ..direct_flight_period.rollout import round_schedule
from ..direct_flight_stream.state import DAYS,schedule
from ..direct_flight_delay.route import assignment
from ..direct_flight_finalize.end import Final
from ..direct_flight_mesh.model import INF


ARMS = ("gate","local","matched")+tuple(k+str(j) for k in ("local","matched") for j in range(4))


def clock_price():
    count = factorial(32)//factorial(8)**4
    return dict(per_window=(count-1).bit_length(),joint=(count**144-1).bit_length(),
                simple=7*144*8)


def calendar(src,seed,fresh):
    layouts,slots = [],[]
    order,_ = assignment(seed)
    for d,day in enumerate(DAYS):
        queries = schedule(src.world.held,day)
        if fresh:
            queries = sorted(queries,key=lambda q:digest(
                ["flight-retime-v1",seed,day,q.origin,q.dest,q.profile]))
        today = {3*src.roster[q.origin,q.dest]+q.profile:divmod(j//8,4)
                 for j,q in enumerate(queries)}
        check(len(today)==384,"one task per slot")
        slots.append(today)
        layouts.append(round_schedule(queries,order[d],src.roster))
    return layouts,slots,digest([sorted(day.items()) for day in slots])


class Verify:
    def __init__(self,agent,source,event,price):
        self.agent = agent
        self.source = source
        self.q = event.q
        self.limit = price

    def __bool__(self):
        result = self.source.selected(self.q,1)
        self.agent.calls += 1
        self.agent.scans += result.scans
        return result.price is not None and result.price<=self.limit


class Phase(Final):
    def __init__(self,edges,name):
        check(name in ARMS,"filter")
        self.phase = int(name[-1]) if name[-1].isdigit() else None
        key = name if self.phase is None else name[:-1]
        super().__init__(edges,key,"broadcast")
        self.calls = self.scans = self.conflicts = self.skipped = 0
        self.exercises = []

    def prepare(self,i,book):
        seed,reply,full = super().prepare(i,book)
        if seed and self.phase is not None and self.slots[seed[0][0]][1]!=self.phase:
            self.skipped += 1
            seed = ()
        return seed,reply,full

    def publish(self,t,slots,seen,pending,books,root,up,down,reverse,source):
        self.slots = slots
        next_keys = {k for k,(p,j) in slots.items() if p==1+(t-1)%12}
        self.plan(t,seen,next_keys)
        orders = []
        rights = self.root.rights.copy()
        for e,k,event,local in pending:
            v = INF if t%12==1 else self.local.public.get(k,INF)
            if v<event.primary<=local:
                ticket = e//384,e%8
                if ticket in rights:
                    self.conflicts += 1
                    continue
                rights.add(ticket)
                orders.append((e,k,event.primary,local,Verify(self,source,event,v)))
                self.exercises.append([e,k])
        self.step(t,orders,books,root,up,down,reverse)
        check(self.root.rights==rights and self.calls==len(self.root.sales),"one authorized verification")

    def record(self,events):
        row = self.extract(events)
        check(self.calls==row[0].bit_count() and len(self.exercises)==self.calls,"invoice")
        check([e for e,k in self.exercises]==[e for e,m in self.root.sales],"grants")
        if self.phase is None:
            check(not self.skipped,"all enabled")
        return dict(record=row,events=self.exercises,calls=self.calls,scans=self.scans,
                    conflicts=self.conflicts,skipped=self.skipped)
