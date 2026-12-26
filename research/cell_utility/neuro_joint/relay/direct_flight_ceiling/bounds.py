"""Finite exercise certificates. Every selected slot or day uses hindsight."""
from types import SimpleNamespace
from ..direct_flight.simulator import check
from ..direct_flight_adapt.topology import Adaptive


SHIFTS = range(6)
OBJECTIVES = ("hit","net","net8","net32")
FIELDS = ("events","wire","writes","questions")


def score(row):
    e,w,z,q = row
    count = e.bit_count()
    net = 1000*count-w
    return count,net,net-8*z,net-32*z


def combine(rows):
    events = wire = writes = questions = 0
    for e,w,z,q in rows:
        check(not events&e,"date sets disjoint")
        events |= e
        wire += w
        writes += z
        questions += q
    return [events,wire,writes,questions]


def select(rows,date,j):
    check(len(rows)==6 and 0<=j<4,"six alternatives")
    return max(SHIFTS,key=lambda a:(score(rows[a])[j],-((a-date)%6)))


def slots(day,events,rows):
    check(len(rows)==6 and 0<=day<12,"table")
    current = {}
    active = 0
    for index,(e,k) in enumerate(events):
        if e//384==day:
            current[k] = current.get(k,0) | (1<<index)
            active |= 1<<index
    union = 0
    for row in rows:
        check(not row[0]&~active,"today")
        union |= row[0]
    changes = {}
    attained = 0
    for k,mask in current.items():
        best = max(SHIFTS,key=lambda a:((rows[a][0]&mask).bit_count(),-((a-day)%6)))
        if best!=day%6:
            changes[k] = best
        attained |= rows[best][0]&mask
    check(not attained&~union,"upper bound")
    return changes,attained,union


class Schedule:
    def __init__(self,day,default,changes):
        self.day = day
        self.default = default
        self.changes = changes

    def __getitem__(self,k):
        offset = self.changes.get(k,self.default)
        return offset,offset!=self.day%6,False


class Replay(Adaptive):
    def __init__(self,edges):
        self.assignment = SimpleNamespace(day=-1)
        super().__init__(self.assignment,edges,255)
        self.ledger = []

    def bill(self):
        return sum(self.price_bytes)+self.control,self.writes,len(self.root.history.schedule)

    def run_day(self,tape,events,day,offset,changes=None):
        check(day==len(self.ledger) and len(tape)==12,"ordered days")
        plan = Schedule(day,offset,changes or {})
        self.assignment.day = day
        self.assignment.shift = plan
        previous = self.bill()
        start = len(self.root.sales)
        for i,args in enumerate(tape):
            check(args[0]==day*12+i+1,"calendar")
            self.step(*args)
        sales = self.root.sales[start:]
        mask = sum(1<<events.index(e) for e,m in sales)
        check(mask.bit_count()==len(sales),"independent buyer rights")
        entry = [mask]+[v-u for u,v in zip(previous,self.bill(),strict=True)]
        self.ledger.append(entry)
        return entry

    def check(self,events):
        check(self.extract(events)==combine(self.ledger)+[0],"day bills")
        return self.ledger


def verify(cases,policy,day,default,changes):
    # Same owner, amount and grant as the corresponding constant shift.
    for j in range(day*12,12*(day+1)):
        for prop in ("prices","owners"):
            available = [getattr(p,prop)[j] for p in cases]
            keys = set().union(*available)
            expected = {}
            for k in keys:
                row = available[changes.get(k,default)]
                if k in row:
                    expected[k] = row[k]
            check(getattr(policy,prop)[j]==expected,"slot provenance")


class Panel:
    def __init__(self,edges,events):
        self.ids = events
        self.cases = [Replay(edges) for _ in SHIFTS]
        self.daily = [Replay(edges) for _ in OBJECTIVES]
        self.slot = Replay(edges)
        self.rotation = Replay(edges)
        self.positions = {}
        self.changes = []
        self.union = 0

    def solve(self,tape,d,reverse):
        for t,orders,*_ in tape:
            for e,k,direct,local,paid in orders:
                if paid:
                    check(e in self.ids and e//384==d and e not in self.positions,"prior positives")
                    self.positions[e] = k
        rows = [None]*6
        for a in (reversed(SHIFTS) if reverse else SHIFTS):
            rows[a] = self.cases[a].run_day(tape,self.ids,d,a)
        old = self.rotation.run_day(tape,self.ids,d,d%6)
        check(old==rows[d%6],"daily rotation")
        verify(self.cases,self.rotation,d,d%6,{})
        for j,p in enumerate(self.daily):
            best = select(rows,d,j)
            check(p.run_day(tape,self.ids,d,best)==rows[best],"daily net reconstruction")
            verify(self.cases,p,d,best,{})
        routing = [(e,self.positions.get(e)) for e in self.ids]
        changes,expected,union = slots(d,routing,rows)
        subject = self.slot.run_day(tape,self.ids,d,d%6,changes)
        check(subject[0]==expected,"slot upper bound attained")
        verify(self.cases,self.slot,d,d%6,changes)
        self.changes.extend([d,k,m] for k,m in sorted(changes.items()))
        self.union |= union
        check(all(r[3]==subject[3] for r in rows),"one forward per owner")

    def finish(self,prior):
        check(sorted(self.positions)==self.ids,"all events")
        pairs = [[e,self.positions[e]] for e in self.ids]
        check(len({(e//384,e%8) for e in self.ids})==len(self.ids),"distinct rights")
        rotation = self.rotation.check(self.ids)
        check(combine(rotation)+[0]==prior,"same rotating baseline")
        return dict(events=pairs,choices=self.changes,union=self.union,rotation=rotation,
                    trials=[c.check(self.ids) for c in self.cases],
                    daily=[c.check(self.ids) for c in self.daily],
                    slot=self.slot.check(self.ids))
