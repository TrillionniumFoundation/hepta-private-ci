"""Trusted offline populations. The bit indexed by m refers to supply mask m."""
from collections import Counter,defaultdict
from ..direct_flight.simulator import check
from ..direct_flight_withdraw.protocol import measure,transaction
from ..direct_flight_hint.history import price
from ..direct_flight_half.front import combine
from ..direct_flight_mesh.model import INF
from ..direct_flight_monotone.match import METHODS,receiver


MASKS = range(256)
ALL = (1<<256)-1
FULL = 1<<255
HAS = tuple(sum(1<<m for m in MASKS if m>>i&1) for i in range(8))
SUPPLY = tuple(sum(1<<m for m in MASKS if m&q==q) for q in MASKS)
PEERS = tuple(range(1,8))


def cheaper(previous,value):
    valid = ALL
    for (v,mask),pop in previous.items():
        if v<=value:
            valid &= ~pop
    return valid


def prices(previous,bids):
    taken = 0
    new = {}
    for (v,n,mask,aid),pop in sorted(bids.items()):
        win = pop & ~taken
        if win:
            new[v,mask] = new.get((v,mask),0)|win
            taken |= win
    for key,pop in previous.items():
        left = pop & ~taken
        if left:
            check(not new.get(key,0)&left,"strict price")
            new[key] = new.get(key,0)|left
    return new,taken


def split(fields):
    groups = {():ALL}
    for key,value,scope in fields:
        if not scope:
            continue
        nxt = {}
        for payload,old in groups.items():
            if old & scope:
                nxt[payload+((key,value),)] = old & scope
            if old & ~scope:
                nxt[payload] = old & ~scope
        groups = nxt
    check(sum(v.bit_count() for v in groups.values())==256,"partition")
    return groups


class Ledger:
    def __init__(self,edges,key,events):
        check(key in METHODS,"mode")
        self.edges = edges
        self.matched = key=="matched"
        self.indices = {e:j for j,e in enumerate(events)}
        check(len(self.indices)==len(events)==len({(e//384,e%8) for e in events}),"one right")
        self.charges = defaultdict(lambda:[0]*5)
        self.stats = Counter()
        self.t = 0

    def orders(self,requests):
        for e,k,direct,local,paid in requests:
            if direct>local:
                continue
            seen = 0
            for (value,mask),pop in self.old.get(k,{}).items():
                if value>=direct:
                    continue
                check(paid and e in self.indices and not seen&pop,"eligible")
                providers = mask&~(1<<(e%8))
                check(pop&~SUPPLY[providers]==0,"active participants")
                amount,writes = transaction(e,k,direct,value,providers)
                self.stats["controls"] += 1
                self.stats["logical_controls"] += pop.bit_count()
                row = self.charges[pop]
                row[0] |= 1<<self.indices[e]
                row[1] += amount
                row[2] += writes
                seen |= pop

    def payload(self,t,up,fields,mask):
        if not fields:
            return
        for values,pop in split(fields).items():
            if not values:
                continue
            pieces,reply,complete = [],{},{}
            for key,x in values:
                if key=="piece":
                    pieces.append(x)
                elif key=="reply":
                    reply[x[0]] = x[1]
                else:
                    check(key=="complete","known field")
                    complete[x[0]] = x[1]
            check(len(pieces)+len(reply)+len(complete)==len(values),"no duplicate fields")
            partial,whole = measure(t,self.edges,up,pieces,reply,complete,mask)
            self.charges[pop][1] += partial+whole
            self.stats["frames"] += 1
            self.stats["logical_frames"] += pop.bit_count()

    def quotes(self,t,books,root):
        uploads,downloads = [[] for _ in range(8)],[[] for _ in range(8)]
        pending = defaultdict(lambda:defaultdict(int))
        sender = Counter()
        def submit(k,v,owner,priority,pop):
            if pop:
                pending[k][v,owner.bit_count(),owner,priority] |= pop
        # Only previously received questions may be answered here.
        for i,book in enumerate(books):
            answers = {}
            for k,(owner,row) in self.inbox[i].items():
                value = price(row,self.edges,book.index)
                if value>=book.full.get(k,INF):
                    continue
                mask = (1<<i)|(1<<owner)
                pop = SUPPLY[mask]&cheaper(self.old.get(k,{}),value)
                self.stats["reply"] += 1
                self.stats["hidden_reply"] += int(not pop&FULL)
                submit(k,value,mask,1,pop)
                if pop:
                    uploads[i].append(("reply",(k,value),pop))
                    sender[i,k,value] |= pop
                    answers[k] = pop
            for k,value in book.full.items():
                pop = HAS[i]&cheaper(self.old.get(k,{}),value)&~answers.get(k,0)
                submit(k,value,1<<i,0,pop)
                if i:
                    self.stats["complete"] += 1
                    self.stats["hidden_complete"] += int(not pop&FULL)
                    if pop:
                        uploads[i].append(("complete",(k,value),pop))
                        sender[i,k,value] |= pop
        for i,book in enumerate(books):
            for row in book.parts:
                k = row[0]
                if row in self.known[i] or row[-1]>book.own.get(k,INF):
                    continue
                self.known[i].add(row)
                self.cache[k].add((i,*row[1:]))
                if i:
                    uploads[i].append(("piece",row,HAS[i]))
                    self.stats["seed"] += 1
                    if self.matched and t%12<11 and (i,k) not in self.sent:
                        j = receiver(i,(t-1)//12)
                        check(k not in self.inbox[j],"fixed owner")
                        self.sent.add((i,k))
                        self.inbox[j][k] = (i,row)
                        downloads[j].append(("piece",row,HAS[i]))
                        self.charges[HAS[i]][3] += 1
                        self.charges[HAS[i]&~HAS[j]][4] += 1
                break
        for k,v,mask in combine(self.cache,self.edges,root):
            pop = SUPPLY[mask]&cheaper(self.old.get(k,{}),v)
            submit(k,v,mask,0,pop)
        for k,bids in pending.items():
            self.old[k],taken = prices(self.old.get(k,{}),bids)
            states = Counter()
            for (v,mask),pop in self.old[k].items():
                states[v] |= pop&taken
            for v,active in states.items():
                if not active:
                    continue
                for i in PEERS:
                    missing = active&~sender[i,k,v]
                    if missing:
                        downloads[i].append(("complete",(k,v),missing))
        return uploads,downloads

    def step(self,t,orders,books,root,up,down,reverse):
        check(t==self.t+1 and t<=144,"date")
        self.t = t
        if t%12==1:
            self.old,self.sent = {},set()
            self.known = [set() for _ in range(8)]
            self.inbox = [{} for _ in range(8)]
            self.cache = defaultdict(set)
        self.orders(orders)
        if not t%12:
            return
        uploads,downloads = self.quotes(t,books,root)
        for i in (reversed(PEERS) if reverse else PEERS):
            self.payload(t,True,uploads[i],up[i])
            self.payload(t,False,downloads[i],down[i])

    def expand(self):
        result = [[0]*5 for _ in MASKS]
        for pop,(events,*charges) in self.charges.items():
            check(0<pop<=ALL,"nonempty")
            while pop:
                cell = pop&-pop
                row = result[cell.bit_length()-1]
                check(not row[0]&events,"one exercise")
                row[0] |= events
                for i,q in enumerate(charges,1):
                    row[i] += q
                pop ^= cell
        return result
