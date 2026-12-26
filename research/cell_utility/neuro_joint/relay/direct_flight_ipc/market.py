"""A trusted historical replay. Each client sees only its own data and stream."""
from collections import defaultdict
from dataclasses import dataclass

from ..direct_flight.simulator import check
from ..direct_flight_witness.price import INF,SLOTS
from ..direct_flight_grant.grant import Right, NONE
from ..direct_flight_admit.admission import bound, describe
from ..direct_flight_511.register import LOCAL
from ..direct_flight_evidence.evidence import WORD
from .channel import PAIR, next_item, label

DENIED = 9
PROFILES = {
    "support": ("none","context",0),
    "unlimited": ("free","context",20000),
    "joint": ("both","context",20000),
    "absolute": ("both","absolute",20000),
    "incremental": ("remote","context",20000),
    "deny": ("both","context",511),
}


@dataclass
class Work:
    seed: int
    facts: list
    proposals: dict
    direct: dict
    outcomes: dict
    enabled: bool = True
    interrupt: bool = False


class Local:
    def __init__(self, i, work, arm):
        self.i, self.work, self.arm = i, work, arm
        self.history, self.public = {}, {}
        self.notices, self.hidden = [], []
        self.published, self.receipts = [], []
        self.used = False
        self.registered = {}
        self.seller = {}

    def prepare(self, seq):
        if seq % 12 == 1:
            self.public, self.seller = {}, {}
        if seq % 12:
            self.history[seq] = self.public.copy()
        request, bids = None, {}
        if self.arm == "none":
            return request,bids
        for j,k,price,local in self.work.direct.get(seq,()):
            check(j//4+1 == seq and 0 <= k < SLOTS and price < INF, "buyer calendar")
            own = local < price
            if not own and self.public.get(k, INF) >= price:
                continue
            if (self.arm != "free" and self.notices) or (self.arm == "remote" and own):
                continue
            check(not self.notices or self.notices[-1][0]//48 < j//48, "one notice per date")
            self.notices.append((j, k | (LOCAL if own else 0), price))
            if not own:
                request = (8*j+self.i,k,price)
        rows = self.work.proposals.get(seq,{})
        check(seq % 12 or not rows, "expired")
        if self.arm != "free":
            rows = {} if self.used or not rows else {min(rows):rows[min(rows)]}
        self.registered[seq] = rows.copy()
        for k, v in sorted(rows.items()):
            self.used = True
            if v < self.public.get(k,INF):
                bids[k] = v
            elif self.i:
                self.hidden.append((seq,k,v))
        return request,bids

    def valid(self, e, k, v):
        return self.work.enabled and any(i == k and x == v and 12*(e//384) < t <= e//32
                                         for t,i,x in self.published)

    def install(self, seq, bids, reply):
        for k,v in bids.items():
            self.published.append((seq,k,v))
        self.public.update(bids)
        self.public.update(reply)

    def commands(self, lane, seq, request):
        while True:
            first,e = next_item(lane.read,seq)
            if e is None:
                check(request is None and not any(x == "pending" for x in self.seller.values()),
                      "unfinished command")
                return lane.install(seq,first)
            if e % 8 == self.i:
                check(request and e == request[0], "unsolicited decision")
                winner = lane.read(1)[0]
                check(winner <= DENIED and winner != self.i, "buyer decision")
                lane.write("buyer", WORD.pack(label(e)))
                if winner < NONE:
                    outcome = self.work.outcomes[e]
                    lane.tell("buyer_result",e,int(outcome))
                self.receipts.append([e,winner])
                request = None
            elif e not in self.seller:
                k,v = PAIR.unpack(lane.read(PAIR.size))
                yes = self.valid(e,k,v)
                lane.tell("seller",e,int(yes))
                self.seller[e] = "pending" if yes else "refused"
            else:
                check(self.seller[e] == "pending", "second invitation")
                code = lane.read(1)[0]
                check(code in (0,1), "result")
                lane.write("seller_result",WORD.pack(label(e)))
                self.seller[e] = "settled"
                self.receipts.append([e,int(code)])


class Root:
    def __init__(self, local, lanes, arm, opening):
        self.local,self.lanes = local,lanes
        self.hold = 512 if arm == "free" else (0 if arm == "none" else 511)
        self.cash = opening-self.hold
        self.archive, self.book = {}, defaultdict(list)
        self.receipts,self.served,self.slots = [],set(),set()

    def store(self, seq, bids):
        if seq % 12 == 0:
            check(not any(bids), "no last bids")
            return
        if seq % 12 == 1:
            self.book.clear()
        # The root's suppressed local proposal is part of the scope only if registered.
        self.archive[seq] = [row.copy() for row in bids]
        self.archive[seq][0] = self.local.registered.get(seq,{})
        for i,row in enumerate(bids):
            for k,v in row.items():
                check(v < self.local.public.get(k,INF), "stale submission")
                self.book[k].append((seq,i,v))

    def event(self, request):
        e,k,p = request
        j,i = divmod(e,8)
        check(0 <= k < SLOTS and 0 <= p < INF, "terms")
        check((j//48,i) not in self.served and (j//48,k) not in self.slots, "duplicate request")
        self.served.add((j//48,i))
        self.slots.add((j//48,k))
        choices = {}
        for t,s,x in self.book[k]:
            if s != i and 12*(j//48) < t <= j//4 and x < p:
                choices.setdefault(s,(t,s,x))
        check(choices,"no prior supporting bid")
        return Right(j,i,k,p,tuple(sorted(choices.values())))

    def transact(self, event, admit):
        e,i,k = event.number,event.buyer,event.slot
        winner = NONE if admit else DENIED
        fees = 0
        if admit:
            for _,s,x in event.offers:
                yes = self.lanes[s].invite(e,k,x) if s else self.local.valid(e,k,x)
                fees += 13*int(s != 0)
                if yes:
                    winner = s
                    break
        if i:
            self.lanes[i].decision(e,winner)
        success = False
        if winner < NONE:
            success = self.lanes[i].answer("buyer_result",e,(0,1)) if i else int(self.local.work.outcomes[e])
            fees += 5*int(i != 0)
            if winner:
                self.lanes[winner].tell("seller_result", e, success)
                fees += 5
        self.receipts.append([e,winner,int(success),fees])
        return int(admit)*1000+fees-2000*int(success)

    def serve(self, requests):
        batches = defaultdict(list)
        for arg in sorted(requests):
            event = self.event(arg)
            batches[event.batch].append(event)
        for rows in batches.values():
            remaining = self.cash
            decisions = []
            for event in rows:
                limit = bound(describe(event),"instant")
                yes = remaining >= limit
                if yes:
                    remaining -= limit
                decisions.append((event,yes))
            debit = sum(self.transact(x,yes) for x,yes in decisions)
            self.cash -= debit
            check(self.cash >= remaining >= 0, "no borrowing")
