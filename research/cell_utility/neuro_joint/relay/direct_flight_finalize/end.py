"""Final-window publication on trusted, active links."""
from collections import Counter
from ..direct_flight.simulator import check
from ..direct_flight_deadline.retire import Timed,KEYS
from ..direct_flight_mesh.model import INF
from ..direct_flight_withdraw.protocol import transaction,measure

RULES = ("deadline","broadcast","buyer","wrong","expired")


class Final(Timed):
    def __init__(self,edges,key,mode):
        check(mode in RULES[1:],"policy")
        super().__init__(edges,key,"deadline")
        self.mode = mode
        self.info = Counter()

    def plan(self,t,consumed,future,sinks=None):
        if self.mode in ("buyer","wrong"):
            check(sinks is not None and all(k in sinks for k in future),"target")
            self.targets = {k:(sinks[k]+int(self.mode=="wrong"))%8 for k in future}
        else:
            check(sinks is None,"no identities")
            self.targets = {}
        self.observe(t,consumed,future)

    def prepare(self,i,book):
        # Final quotes refer only to keys without any earlier public price.
        old = self.local.public
        self.local.public = {}
        seed,reply,full = self.offer(i,book)
        self.local.public = old
        due = self.root.next_window
        return seed,{k:v for k,v in reply.items() if k in due},{k:v for k,v in full.items() if k in due}

    def contribution(self,i,k,v):
        self.evidence[i][k] = min(self.evidence[i].get(k,INF),v)

    def step(self,t,orders,books,root,up,down,reverse):
        if t%12==1:
            self.known = [set() for _ in range(8)]
            self.seen = [{} for _ in range(8)]
            self.local.public = {}
            self.informed = [{} for _ in range(8)]
            self.evidence = [{} for _ in range(8)]
        self.local.local = root
        self.root.open(t)
        old = self.local.public
        for e,k,direct,local,paid in sorted(orders):
            buyer = e%8
            v = old.get(k,INF)
            if not v<direct<=local:
                continue
            check(paid,"within bought references")
            if buyer and self.informed[buyer].get(k,INF)!=v:
                check(self.mode=="wrong","reachable buyer")
                self.info["missed"] += 1
                continue
            mask = self.root.award((e,k,direct))
            for i in range(1,8):
                if mask>>i&1:
                    check(self.evidence[i].get(k,INF)<=v and self.informed[i].get(k)==v,"price evidence")
            amount,writes = transaction(e,k,direct,v,mask)
            self.control += amount
            self.writes += writes
            self.root.sales.append([e,mask])

        cells = range(7,-1,-1) if reverse else range(8)
        props = [((),{},{}) for _ in cells]
        if t%12:
            for i in cells:
                pieces,reply,full = props[i] = self.prepare(i,books[i])
                if not i:
                    continue
                a,b = measure(t,self.local.edges,True,*props[i],up[i])
                self.price_bytes[0] += a
                self.price_bytes[2] += b
                self.sent += len(pieces)
                self.answers += len(reply)
                for part in pieces:
                    self.contribution(i,part[0],part[-2])
                for k,v in (reply|full).items():
                    self.contribution(i,k,v)
                    self.informed[i][k] = v

        before = self.root.owners.copy()
        proposed,forward = self.root.merge(t,props)
        due = self.root.next_window
        current = {k:v for k,v in proposed.items() if k in due}
        check(not set(old)&set(current),"each price published once")
        self.root.owners = before|{k:self.root.owners[k] for k in current}
        self.local.public = old|current
        for i in cells:
            if not i:
                continue
            missing = {}
            for k,v in current.items():
                supplier = bool(self.root.owners[k]>>i&1)
                address = self.targets.get(k)
                if address is None or i==address or supplier:
                    own = self.informed[i].get(k,INF)
                    check(v<=own,"minimum")
                    if v<own:
                        missing[k] = v
                        self.info["corrections"] += 1
                        if address is not None and i==address and not supplier:
                            self.info["target_only"] += 1
            a,b = measure(t,self.local.edges,False,forward[i],{},missing,down[i])
            self.price_bytes[1] += a
            self.price_bytes[3] += b
            self.informed[i].update(missing)
            for row in forward[i]:
                check(row[0] not in self.seen[i],"one request")
                self.seen[i][row[0]] = row
        for k,v in current.items():
            for i in range(1,8):
                if not self.targets or i==self.targets[k] or self.root.owners[k]>>i&1:
                    check(self.informed[i].get(k)==v,"buyer or winner learns final quote")


def methods(edges,reverse):
    policies = [(k,r) for k in KEYS for r in RULES]
    if reverse:
        policies.reverse()
    return {(k,r):Timed(edges,k,r) if r=="deadline" else Final(edges,k,r) for k,r in policies}


def progress(cases,t,seen,upcoming,sinks,step):
    current = set().union(*seen)
    expected = {}
    for (key,rule),service in cases.items():
        view = [(k,v) for k,v,s in service.before(t,current)]
        check(expected.setdefault(key,view)==view,"same pre-exercise prices")
        if rule=="deadline":
            service.observe(t,seen,upcoming)
        else:
            service.plan(t,seen,upcoming,sinks if rule in ("buyer","wrong") else None)
        service.step(t,*step)
    return expected
