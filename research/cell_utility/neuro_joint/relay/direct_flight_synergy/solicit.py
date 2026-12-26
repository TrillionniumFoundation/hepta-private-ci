"""Cost established links separately from past query replication in the harness."""
from itertools import product
from ..direct_flight.simulator import check
from .links import cheapest,grant,INF

PLANS = tuple(product((1,-1),(1,2,4,7),(False,True),(False,True)))
FIELDS = ("hit","solo","two","queries","empty","nonempty","raw","unique","sent","repeated",
          "requests_wire","authorization_wire","messages","rounds","active_links","setup","net_active",
          "net_new","overhead_8","overhead_32","tool","income","reward","scans","setup_messages")


def label(setting):
    d,n,gate,stop = setting
    return f"{'forward' if d==1 else 'back'}_{n}_{'local' if gate else 'open'}_{'stop' if stop else 'all'}"


def neighbors(buyer,d,n):
    return [(buyer+d*i)%8 for i in range(1,n+1)]


def pair(i,j):
    return min(i,j),max(i,j)


def overhead(count):
    return 172*count


def provision(setting):
    d,n,_,_ = setting
    return {pair(i,j) for i in range(8) for j in neighbors(i,d,n) if i and j}


def winner(q,own,seen):
    # Use only offers already received. Two-supplier eligibility follows the single-supplier test.
    choices = []
    for i,r in seen.items():
        if cheapest(own+r.sent,q.price) != INF:
            choices.append(1<<i)
    if choices:
        return min(choices)
    for i,r in seen.items():
        for j,s in seen.items():
            if i < j and cheapest(r.sent+s.sent,q.price) != INF:
                choices.append((1<<i)|(1<<j))
    return min(choices,default=0)


class Service:
    def __init__(self,setting):
        self.setting = setting
        self.bought = set()
        self.suppliers = [0]*8
        self.counts = {k:0 for k in FIELDS}
        self.links = set() if setting is None else provision(setting)

    def order(self,q,own,ask,oracle=()):
        buyer = q.buyer
        if self.setting is None:
            peers = list(oracle)
            early = False
        else:
            d,n,gate,early = self.setting
            if gate and not own:
                return 0
            peers = neighbors(buyer,d,n)
        ledger = self.counts
        received,prior = {},set()
        chosen = 0
        for i in peers:
            check(i not in received and i != buyer,"distinct partners")
            quote = received[i] = ask(i)
            ledger["queries"] += 1
            ledger["empty" if not quote.sent else "nonempty"] += 1
            ledger["raw"] += quote.raw
            ledger["unique"] += quote.unique
            ledger["sent"] += len(quote.sent)
            ledger["repeated"] += len(prior.intersection(quote.sent))
            prior.update(quote.sent)
            ledger["requests_wire"] += quote.wire
            ledger["messages"] += 3
            if early:
                ledger["rounds"] += 1
                chosen = winner(q,own,received)
                if chosen:
                    break
        if peers and not early:
            ledger["rounds"] += 1
            chosen = winner(q,own,received)
        if not chosen:
            return 0
        check(q.event not in self.bought, "single right")
        self.bought.add(q.event)
        count = chosen.bit_count()
        check(count in (1,2),"size")
        ledger["hit"] += 1
        ledger["solo" if count == 1 else "two"] += 1
        for i in received:
            if chosen >> i & 1:
                fee = grant(q,i)
                ledger["authorization_wire"] += fee
                ledger["messages"] += 5
                self.suppliers[i] += 8000//count
        return chosen

    def finish(self):
        v = self.counts
        h = v["hit"]
        check(v["empty"]+v["nonempty"] == v["queries"] and v["solo"]+v["two"] == h, "counts")
        check(v["requests_wire"] == 14*v["queries"]+10*v["sent"],"solicitation")
        check(v["authorization_wire"] == 18*(h+v["two"]),"consumption")
        check(sum(self.suppliers) == 8000*h, "one reward")
        v["tool"],v["reward"],v["income"],v["scans"] = 1000*h,8000*h,10000*h,19*h
        v["active_links"] = len(self.links)
        v["setup"],v["setup_messages"] = overhead(len(self.links)),4*len(self.links)
        v["net_active"] = 1000*h-v["requests_wire"]-v["authorization_wire"]
        v["net_new"] = v["net_active"]-v["setup"]
        for fee in (8,32):
            v[f"overhead_{fee}"] = v["net_new"]-fee*(v["messages"]+v["setup_messages"])
        return dict(counts=[v[k] for k in FIELDS],rewards=self.suppliers)
