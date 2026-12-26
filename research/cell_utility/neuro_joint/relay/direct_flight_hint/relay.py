"""Causal, one new disclosed seed per slot per date. Replies are never immediate."""
from fractions import Fraction
from ..direct_flight.simulator import check
from ..direct_flight_synergy.links import INF
from ..direct_flight_half.root import Router,FIELDS
from ..direct_flight_half.codec import transfer
from ..direct_flight_half.front import combine
from .history import price
from .wire import send


RULES = ("gate",) + tuple(f"{s}_{j}" for s in ("past","last","wrong") for j in ("private","notify"))
EXTRA = ("screened","repeat","redundant","qualified","originated","forwarded",
         "terminal","relayed","relayed_batches","down_bytes","answers","answer_bytes",
         "active_seed_steps","response_updates","root_seeds","reused","active_receiver_steps")
COLUMNS = FIELDS+EXTRA


class Directed(Router):
    def __init__(self,key):
        super().__init__("one")
        self.counts.update({k:0 for k in EXTRA})
        self.rule,mode = key.split("_")
        self.notify = mode=="notify"

    def reset(self):
        super().reset()
        self.source = {}
        self.seen = [{} for _ in range(8)]
        self.applied = set()

    def choose(self,i,cell,screened):
        counts = self.counts
        rows = screened[self.rule]
        counts["screened"] += len(rows)
        first = []
        for row in rows:
            k,d = row[0],row[-1]
            if row in self.known[i]:
                counts["repeat"] += 1
            elif min(cell.price.get(k,INF),self.public.get(k,INF)) < d:
                counts["redundant"] += 1
            else:
                counts["qualified"] += 1
                if not first:
                    first.append(row)
        return first

    def sync(self,t,cells,edges,projects,screened,catalogues,reverse):
        check(1<=t<=144 and t%12,"live")
        old = self.public
        counts = self.counts
        candidates,bids,local = {},{},{}
        order = range(7,-1,-1) if reverse else range(8)
        for i in order:
            raw = cells[i].proposals(old,True)
            full = {k:v for k,v in raw.items() if v<65536}
            counts["narrow_missing"] += len(raw)-len(full)+projects[i][1]
            parts = self.choose(i,cells[i],screened[i])
            reply = {}
            for k,row in self.seen[i].items():
                value = price(row,edges,catalogues[i])
                if value < min(old.get(k,INF),full.get(k,INF)):
                    reply[k] = value
                    full.pop(k,None)
            if i:
                parts,reply,full,used,whole = send(t,parts,reply,full)
                counts["half_batches"] += int(bool(used))
                counts["half_bytes"] += used
                counts["complete_up"] += whole
                counts["answers"] += len(reply)
                counts["answer_bytes"] += 4*len(reply)
            self.accept(i,parts)
            local[i] = full | reply
            for row in parts:
                k = row[0]
                counts["originated"] += int(not i)
                candidate = (Fraction(row[-2],row[-1]),row,i)
                candidates[k] = min(candidates.get(k,candidate),candidate)
            for k,v in full.items():
                bids[k] = min(bids.get(k,(INF,)),(v,1,1<<i,0))
            for k,v in reply.items():
                at,owner,row = self.source[k]
                check(at<t and owner!=i and self.seen[i][k]==row and v<row[-1],"known exact seed")
                counts["reused"] += int(k in self.applied)
                self.applied.add(k)
                bids[k] = min(bids.get(k,(INF,)),(v,2,(1<<i)|(1<<owner),1))
        for k,v,mask in combine(self.cache,edges,cells[0]):
            counts["joins"] += 1
            if v < old.get(k,INF):
                bids[k] = min(bids.get(k,(INF,)),(v,2,mask,0))
        updated = old.copy()
        for k,(v,n,mask,aid) in bids.items():
            check(v<old.get(k,INF) and mask.bit_count()==n,"strict improvement")
            updated[k],self.owners[k] = v,mask
            counts["improved"] += int(n==2)
            counts["response_updates"] += aid
        forward = [[] for _ in range(8)]
        if self.notify:
            for k,(_,row,owner) in candidates.items():
                if k in self.source or updated.get(k,INF) < row[-1]:
                    continue
                if t%12==11:
                    counts["terminal"] += 1
                    continue
                self.source[k] = (t,owner,row)
                counts["forwarded"] += 1
                counts["root_seeds"] += int(owner==0)
                for i in range(1,8):
                    if i!=owner:
                        forward[i].append(row)
        for i in range(1,8):
            known = old | local[i]
            missing = {k:v for k,v in updated.items() if v < known.get(k,INF)}
            received,prices,h,b = transfer(t,forward[i],missing)
            check(known | prices == updated,"reconstructed table")
            for row in received:
                check(row[0] not in self.seen[i],"no duplicate requests")
                self.seen[i][row[0]] = row
            counts["relayed"] += len(received)
            counts["relayed_batches"] += int(bool(h))
            counts["down_bytes"] += h
            counts["complete_down"] += b
            counts["broadcast"] += len(prices)
        counts["active_seed_steps"] += sum(map(len,self.seen))
        counts["active_receiver_steps"] += sum(bool(self.seen[i]) for i in range(8))
        self.public = updated

    def finish(self):
        u = self.counts
        check(u["controls"] == 18*u["requests"] and u["messages"] == 5*u["requests"],"grant")
        check(sum(self.rewards)==8000*u["hit"] and len(self.sales)==u["hit"],"one award")
        check(u["half_bytes"] == 8*u["sent"]+3*u["half_batches"]+u["answer_bytes"],"uplink")
        check(u["down_bytes"] == 8*u["relayed"]+3*u["relayed_batches"],"downlink")
        check(u["relayed"] == 6*u["forwarded"]+u["root_seeds"],"excluded supplier")
        check(u["screened"] == u["repeat"]+u["redundant"]+u["qualified"],"filter")
        u["wire"] = u["half_bytes"]+u["down_bytes"]+u["complete_up"]+u["complete_down"]+u["controls"]
        u["net"] = 1000*u["hit"]-u["wire"]
        u["net8"] = u["net"]-8*u["messages"]
        u["net32"] = u["net"]-32*u["messages"]
        u["ceiling"] = 1000*u["hit"]-u["half_bytes"]-u["down_bytes"]
        return dict(counts=[u[k] for k in COLUMNS],rewards=self.rewards)
