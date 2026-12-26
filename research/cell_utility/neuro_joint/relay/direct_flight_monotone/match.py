"""Independent local commitments with one fixed nonroot inbound owner per day."""
from ..direct_flight.simulator import check
from ..direct_flight_hint.history import price
from ..direct_flight_links.graph import History
from ..direct_flight_mesh.model import Root,INF
from ..direct_flight_half.front import combine
from ..direct_flight_cooperate.game import Supply,MASKS,BITS

METHODS = ("local","matched")


def receiver(owner,day):
    check(1<=owner<=7 and 0<=day<12,"fixed assignment")
    return 1+(owner+day%6)%7


def origin(site,day):
    check(1<=site<=7 and 0<=day<12,"inverse assignment")
    return 1+(site-2-day%6)%7


class Assignment(History):
    def __init__(self):
        super().__init__("rolling1")

    def assign(self,owner,k):
        i = receiver(owner,self.date)
        check(i!=owner and origin(i,self.date)==owner and (k,i) not in self.current,"one receiver")
        self.current[k,i] = owner
        self.issued += 1
        return i


class MatchingRoot(Root):
    def __init__(self,local,key):
        super().__init__(local,"learn2")
        self.matched = key=="matched"
        self.history = Assignment()

    def merge(self,t,proposals):
        old,edges = self.local.public,self.local.edges
        forward = [[] for _ in range(8)]
        if not t%12:
            check(not any(any(q) for q in proposals),"expired date")
            self.history.close()
            return old.copy(),forward
        bids = {}
        def put(k,v,mask,reply=0):
            check(v<old.get(k,INF) and mask.bit_count() in (1,2),"strict")
            bids[k] = min(bids.get(k,(INF,)),(v,mask.bit_count(),mask,reply))
        for i,(seeds,answers,full) in enumerate(proposals):
            check(len(seeds)<=1 and not set(answers)&set(full),"upload")
            for row in seeds:
                k,*piece = row
                check((i,*piece) not in self.cache[k],"new row")
                self.cache[k].add((i,*piece))
                if self.matched and i and (i,k) not in self.source:
                    if t%12==11:
                        self.terminal += 1
                    else:
                        j = self.history.assign(i,k)
                        self.source[i,k] = t,row
                        forward[j].append(row)
            for k,v in answers.items():
                owner = origin(i,self.history.date)
                then,row = self.source[owner,k]
                check(then<t and row[-2]<=v<row[-1],"prior matching")
                self.history.received(k,i,owner)
                put(k,v,(1<<owner)|(1<<i),1)
            for k,v in full.items():
                put(k,v,1<<i)
        for k,v,mask in combine(self.cache,edges,self.local.local):
            if v<old.get(k,INF):
                put(k,v,mask)
        public = old.copy()
        for k,(v,n,mask,aid) in bids.items():
            public[k],self.owners[k] = v,mask
            self.updates += aid
        return public,forward


class Stable(Supply):
    def __init__(self,key,edges,mask):
        check(key in METHODS,"policy")
        super().__init__("learn2",edges,mask)
        self.root = MatchingRoot(self.local,key)

    def offer(self,i,book):
        if not self.active>>i&1:
            return (),{},{}
        public = self.local.public
        full = {k:v for k,v in book.full.items() if v<public.get(k,INF)}
        chosen = ()
        for row in book.parts:
            if row not in self.known[i] and row[-1]<=book.own.get(row[0],INF):
                chosen = (row,)
                self.known[i].add(row)
                break
        replies = {}
        for k,row in self.seen[i].items():
            value = price(row,self.local.edges,book.index)
            if value<min(public.get(k,INF),full.get(k,INF)):
                replies[k] = value
                full.pop(k,None)
        return chosen,replies,full


def check_cover(records,gate,local=None):
    check(len(records)==256,"all masks")
    pairs = [m for m in MASKS if m.bit_count()==2]
    synergy = 0
    for m in MASKS:
        expected = 0
        for b in BITS:
            if b&m:
                expected |= records[b][0]
                check(not records[m^b][0]&~records[m][0],"old event survives")
        if m.bit_count()==2:
            synergy += (records[m][0]&~expected).bit_count()
        for p in pairs:
            if m&p==p:
                expected |= records[p][0]
        achieved = records[m][0]
        check(expected==achieved,"pair closure")
        check(not gate[m][0]&~achieved,"gated cover")
        if local is not None:
            check(not local[m][0]&~achieved,"root-only cover")
    return synergy
