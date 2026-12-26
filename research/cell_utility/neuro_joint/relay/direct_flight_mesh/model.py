"""Local prefix policy and root's table. Network reads live in workers.py."""
from collections import defaultdict
from dataclasses import dataclass,field
from fractions import Fraction
from ..direct_flight.simulator import check
from ..direct_flight_credit.replay import update
from ..direct_flight_witness.price import Cell,INF
from ..direct_flight_half.front import combine,offers
from ..direct_flight_hint.history import Memory,index,price
from ..direct_flight_links.graph import History

METHODS = ("gate","rolling2","learn2")


@dataclass
class Work:
    seed:int
    edges:dict
    facts:list = field(default_factory=lambda:[{} for _ in range(576)])
    legs:list = field(default_factory=lambda:[set() for _ in range(576)])
    direct:dict = field(default_factory=dict)
    outcomes:dict = field(default_factory=dict)
    interrupt:bool = False


class Agent:
    def __init__(self,i,work,key):
        check(key in METHODS,"registered profile")
        self.i = i
        self.edges = work.edges
        self.roster = {edge:k for k,edge in self.edges.items()}
        self.tape = work
        self.gate = key=="gate"
        self.memory = Memory()
        self.sold,self.bought = [],[]

    def prepare(self,t,base):
        if t%12==1:
            self.local = Cell(self.roster)
            self.seen,self.public,self.evidence = {},{},{}
            self.known = set()
            self.used = False
        ask = None
        for j in range(4*(t-1),4*t):
            if j in self.tape.direct:
                q = self.tape.direct[j]
                check(q.event==8*j+self.i and self.edges[q.slot//3]==(q.start,q.end),"buyer")
                if self.public.get(q.slot,INF)<q.price<=self.local.price.get(q.slot,INF):
                    check(not self.used and ask is None,"buyer day")
                    ask = q.event,q.slot,q.price
            self.local.add(self.tape.legs[j])
            base = update(base,self.tape.facts[j])
        full,parts,reply = {},(),{}
        if t%12:
            full = {k:v for k,v in self.local.proposals(self.public,True).items() if v<65536}
            if not self.gate:
                for row in self.memory.screen(offers(self.local,self.edges)[0],self.edges)["past"]:
                    k = row[0]
                    if (row not in self.known and
                        row[-1]<=min(self.local.price.get(k,INF),self.public.get(k,INF))):
                        parts = (row,)
                        break
                if self.seen:
                    catalogue = index(self.local.legs)
                    for k,row in self.seen.items():
                        v = price(row,self.edges,catalogue)
                        if v<min(full.get(k,INF),self.public.get(k,INF)):
                            reply[k] = v
                            full.pop(k,None)
        return base,ask,(parts,reply,full)

    def install(self,t,bids,forward,lower):
        parts,answers,full = bids
        check(not set(full)&set(answers),"exclusive updates")
        for k,v in (full|answers).items():
            check(v<self.public.get(k,INF),"new quote")
            self.public[k] = v
            self.evidence[k] = min(self.evidence.get(k,INF),v)
        for row in parts:
            check(row not in self.known,"new submission")
            self.known.add(row)
            self.evidence[row[0]] = min(self.evidence.get(row[0],INF),row[-2])
        for row in forward:
            check(row[0] not in self.seen and t%12 not in (0,11),"new invitation")
            self.seen[row[0]] = row
        for k,v in lower.items():
            check(v<self.public.get(k,INF),"strict correction")
            self.public[k] = v
        if not t%12:
            check(not (parts or answers or full or forward or lower),"expired prices")
            self.memory.close(t//12-1,self.local)

    def accept(self,k,v):
        # This peer can attest to a submission, not a cross-peer join.
        check(self.public.get(k,INF)==v and self.evidence.get(k,INF)<=v,"prior contribution")

    def result(self,ask,mask):
        e,k,v = ask
        check(not self.used and mask and not mask>>self.i&1 and self.public[k]<v,"decision")
        check(self.tape.outcomes.get(e,False),"paid check only on grant")
        self.used = True
        self.bought.append([e,mask])


class Root:
    def __init__(self,local,key):
        self.local = local
        self.history = History("private" if local.gate else key)
        self.sales = []
        self.rights = set()
        self.terminal = self.updates = 0

    def open(self,t):
        if t%12==1:
            self.cache = defaultdict(set)
            self.source,self.owners = {},{}

    def award(self,ask):
        e,k,v = ask
        ticket = e//384,e%8
        check(ticket not in self.rights and self.local.public[k]<v,"paid right")
        providers = self.owners[k] & ~(1<<(e%8))
        check(providers.bit_count() in (1,2),"external supplier")
        self.rights.add(ticket)
        return providers

    def merge(self,t,proposals):
        old,edges = self.local.public,self.local.edges
        bids,candidates = {},{}
        forward = [[] for _ in range(8)]
        if not t%12:
            check(not any(any(q) for q in proposals),"terminal")
            self.history.close()
            return old.copy(),forward
        def submit(k,v,mask,answer=0):
            check(v<old.get(k,INF) and mask.bit_count() in (1,2),"valid improvement")
            bids[k] = min(bids.get(k,(INF,)),(v,mask.bit_count(),mask,answer))
        for i,(parts,answers,full) in enumerate(proposals):
            check(len(parts)<=1 and not set(full)&set(answers),"one prefix")
            for row in parts:
                k,*piece = row
                check((i,*piece) not in self.cache[k],"new piece")
                self.cache[k].add((i,*piece))
                candidate = Fraction(row[-2],row[-1]),row,i
                candidates[k] = min(candidates.get(k,candidate),candidate)
            for k,v in full.items():
                submit(k,v,1<<i)
            for k,v in answers.items():
                when,owner,row = self.source[k]
                check(when<t and owner!=i and row[-2]<=v<row[-1],"prior exact seed")
                self.history.received(k,i,owner)
                submit(k,v,(1<<i)|(1<<owner),1)
        if not self.local.gate:
            for k,v,mask in combine(self.cache,edges,self.local.local):
                if v<old.get(k,INF):
                    submit(k,v,mask)
        public = old.copy()
        for k,(v,n,mask,answer) in bids.items():
            public[k],self.owners[k] = v,mask
            self.updates += answer
        for k,(_,row,owner) in candidates.items():
            if k in self.source or public.get(k,INF)<row[-1]:
                continue
            if t%12==11:
                self.terminal += 1
                continue
            self.source[k] = t,owner,row
            for i in self.history.recipients(owner,k):
                forward[i].append(row)
        return public,forward
