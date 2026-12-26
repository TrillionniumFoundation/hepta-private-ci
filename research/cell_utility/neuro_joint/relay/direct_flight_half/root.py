"""Send partial updates to a fixed root, receive only complete improved transfers."""
from collections import defaultdict
from ..direct_flight.simulator import check
from ..direct_flight_grant.grant import exchange
from ..direct_flight_synergy.links import INF
from .codec import transfer
from .front import combine

RULES = {"gate":(0,False),"one":(1,True),"all":(None,True),"equal":(None,False)}
FIELDS = ("hit","two","root","requests","sent","updates","duplicates","half_batches","half_bytes",
          "complete_up","complete_down","controls","messages","narrow_missing","wire","net",
          "net8","net32","ceiling","joins","improved","broadcast")


class Router:
    def __init__(self,key):
        self.mode,self.root = RULES[key]
        self.counts = {k:0 for k in FIELDS}
        self.rewards = [0]*8
        self.sales = set()
        self.reset()

    def reset(self):
        self.known = [set() for _ in range(8)]
        self.refreshed = [set() for _ in range(8)]
        self.public,self.owners = {},{}
        self.cache = defaultdict(set)
        self.arrived = set()

    def sale(self,q,allowance,local):
        if local < q.price or self.public.get(q.slot,INF) >= q.price:
            return 0
        check(allowance not in self.sales,"one right")
        self.sales.add(allowance)
        providers = self.owners[q.slot] & ~(1<<q.buyer)
        n = providers.bit_count()
        check(n in (1,2),"one or two sellers")
        self.counts["hit"] += 1
        self.counts["two"] += int(n==2)
        self.counts["root"] += providers&1
        # Each nonroot endpoint in the purchase sees one grant and one result.
        for i in range(8):
            if providers >> i & 1:
                self.rewards[i] += 8000//n
            elif i != q.buyer:
                continue
            if i:
                reply = providers if i == q.buyer else 1
                price = q.price if i == q.buyer else self.public[q.slot]
                self.counts["controls"] += exchange(q.event,reply,(q.slot,price))+exchange(q.event,n)
                self.counts["messages"] += 5
                self.counts["requests"] += 1
        return providers

    def accept(self,i,h):
        for row in h:
            k,*part = row
            check(row not in self.known[i],"no prefunded duplicates")
            self.known[i].add(row)
            self.cache[k].add((i,*part))
            if i:
                self.counts["sent"] += 1
                self.counts["duplicates"] += int(row in self.arrived)
                self.arrived.add(row)
                self.counts["updates"] += int(row[:-1] in self.refreshed[i])
                self.refreshed[i].add(row[:-1])

    def sync(self,t,cells,edges,projects,reverse):
        check(t%12,"day boundary")
        previous = self.public
        full,bids = {},{}
        order = range(7,-1,-1) if reverse else range(8)
        for i in order:
            raw = cells[i].proposals(previous,True)
            complete = {k:x for k,x in raw.items() if x < 65536}
            self.counts["narrow_missing"] += len(raw)-len(complete)
            subset = []
            if self.mode != 0:
                rows,rejected = projects[i]
                self.counts["narrow_missing"] += rejected
                subset = [r for r in rows if r not in self.known[i]][:self.mode]
            if i:
                subset,complete,h,b = transfer(t,subset,complete)
                self.counts["half_batches"] += int(bool(h))
                self.counts["half_bytes"] += h
                self.counts["complete_up"] += b
            self.accept(i,subset)
            full[i] = complete
            for k,x in complete.items():
                bids[k] = min(bids.get(k,(INF,)),(x,1,1<<i))
        for k,x,mask in combine(self.cache,edges,cells[0] if self.root else None):
            self.counts["joins"] += 1
            if x < previous.get(k,INF):
                bids[k] = min(bids.get(k,(INF,)),(x,2,mask))
        updated = previous.copy()
        for k,(v,n,mask) in bids.items():
            check(v < previous.get(k,INF) and mask.bit_count()==n,"strict improvement")
            updated[k],self.owners[k] = v,mask
            self.counts["improved"] += int(n==2)
        for i in order:
            if i:
                known = previous | full[i]
                missing = {k:v for k,v in updated.items() if v < known.get(k,INF)}
                _,received,_,size = transfer(t,(),missing)
                check(known | received == updated,"public table")
                self.counts["complete_down"] += size
                self.counts["broadcast"] += len(received)
        self.public = updated

    def finish(self):
        u = self.counts
        check(u["controls"] == 18*u["requests"] and u["messages"] == 5*u["requests"],"grant")
        check(u["half_bytes"] == 8*u["sent"]+3*u["half_batches"],"record cost")
        check(sum(self.rewards)==8000*u["hit"] and len(self.sales)==u["hit"],"one award")
        u["wire"] = u["half_bytes"]+u["complete_up"]+u["complete_down"]+u["controls"]
        u["net"] = 1000*u["hit"]-u["wire"]
        u["net8"] = u["net"]-8*u["messages"]
        u["net32"] = u["net"]-32*u["messages"]
        u["ceiling"] = 1000*u["hit"]-u["half_bytes"]
        return dict(counts=[u[k] for k in FIELDS],rewards=self.rewards)
