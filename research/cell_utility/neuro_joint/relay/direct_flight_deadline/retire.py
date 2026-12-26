"""Drop obsolete fields without replacing the original private seed."""
from collections import Counter
from math import factorial
from ..direct_flight.simulator import check
from ..direct_flight_stream.state import DAYS,schedule
from ..direct_flight_monotone.match import Stable,MatchingRoot


RULES = ("original","own","shared","deadline")
KEYS = ("gate","local","matched")


def calendar(roster,held):
    out = []
    for date in DAYS:
        day = {}
        for j,q in enumerate(schedule(held,date)):
            k = 3*roster[q.origin,q.dest]+q.profile
            check(k not in day,"unique task")
            day[k] = 1+j//32
        check(len(day)==384 and set(day.values())==set(range(1,13)),"one query per key")
        out.append(day)
    return out


def price():
    # Worst-case fixed-width bits for all labelled assignments
    # of 384 distinct tasks to 12 ordered groups of 32, per day.
    ways = factorial(384)//factorial(32)**12
    bits = (ways-1).bit_length()
    jointly = (ways**12-1).bit_length()
    return dict(day_bits=bits,day_bytes=(bits+7)//8,
                deployment_bytes=12*7*((bits+7)//8),
                joint_bits=jointly,joint_bytes=7*((jointly+7)//8),
                direct_nibbles=12*7*192)


class Broker(MatchingRoot):
    def __init__(self,local,key):
        super().__init__(local,key)
        self.stats = Counter()

    def merge(self,t,offers):
        before = self.owners.copy()
        old = self.local.public
        public,forward = super().merge(t,offers)
        if t%12:
            for k in self.retired:
                if k in public and public.get(k)!=old.get(k):
                    self.stats["late_join"] += 1
                    if k in old:
                        public[k],self.owners[k] = old[k],before[k]
                    else:
                        del public[k],self.owners[k]
            for i,rows in enumerate(forward):
                keep = []
                for row in rows:
                    k = row[0]
                    if k in self.next_window:
                        owner = self.history.current.pop((k,i))
                        self.history.issued -= 1
                        check(self.source[owner,k]==(t,row),"drop before delivery")
                        self.stats["omitted"] += 1
                    else:
                        keep.append(row)
                forward[i] = keep
        return public,forward


class Timed(Stable):
    def __init__(self,edges,key,rule):
        check(key in KEYS and rule in RULES,"registered")
        super().__init__("local" if key=="gate" else key,edges,255)
        self.root = Broker(self.local,key)
        self.full = key=="gate"
        self.rule = rule

    def offer(self,i,book):
        if self.full:
            from ..direct_flight_mesh.model import INF
            seeds,reply = (),{}
            prices = {k:v for k,v in book.full.items() if v<self.local.public.get(k,INF)}
        else:
            # Selection and the local repeat marker run even if the row expires.
            seeds,reply,prices = super().offer(i,book)
        skip = self.seen_tasks[i]
        if not skip:
            return seeds,reply,prices
        kept = tuple(r for r in seeds if r[0] not in skip)
        aid = {k:v for k,v in reply.items() if k not in skip}
        eligible = {k:v for k,v in prices.items() if k not in skip}
        for name,n in (("seed",len(seeds)-len(kept)),("answer",len(reply)-len(aid)),
                       ("price",len(prices)-len(eligible))):
            self.root.stats[name] += n
        return kept,aid,eligible

    def observe(self,t,consumed,future=None):
        check(len(consumed)==8 and all(len(c)==4 for c in consumed),"four per peer")
        if t%12==1:
            self.seen_tasks = [set() for _ in range(8)]
            self.root.retired = set()
        if self.rule=="own":
            for i,keys in enumerate(consumed):
                self.seen_tasks[i].update(keys)
        elif self.rule in ("shared","deadline"):
            merged = set().union(*consumed)
            check(len(merged)==32 and not merged&self.root.retired,"no task repetition")
            self.root.retired.update(merged)
            self.seen_tasks = [self.root.retired]*8
        if self.rule=="deadline":
            check(future is not None and not future&self.root.retired,"next window only")
            self.root.next_window = future
        else:
            check(future is None,"calendar unavailable")
            self.root.next_window = set()

    def before(self,t,keys):
        if t%12==1:
            return []
        return sorted((k,self.local.public[k],self.root.owners[k])
                      for k in keys if k in self.local.public)


def progress(methods,t,seen,tomorrow,step):
    current = set().union(*seen)
    expected = {}
    for (key,rule),service in methods.items():
        view = service.before(t,current)
        check(expected.setdefault(key,view)==view,"same buyer-window prices and provenance")
        service.observe(t,seen,tomorrow if rule=="deadline" else None)
        service.step(t,*step)
    return expected
