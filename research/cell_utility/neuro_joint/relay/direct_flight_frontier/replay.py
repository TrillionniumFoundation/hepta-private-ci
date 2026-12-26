from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,digest
from ..direct_flight_witness.price import Cell,INF
from ..direct_flight_credit.replay import update
from ..direct_flight_delta.codec import combine
from ..direct_flight_hint.history import index,price
from ..direct_flight_mesh.model import Agent,Root
from ..direct_flight_withdraw.protocol import transaction,measure
from .search import Search,STATS,MODES


class Local(Agent):
    def __init__(self,i,work,key,mode):
        super().__init__(i,work,key)
        if not self.gate:
            self.memory = Search(mode,self.edges)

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
                parts = self.memory.find(self.local,self.known,self.public)
                if self.seen:
                    catalogue = index(self.local.legs)
                    for k,row in self.seen.items():
                        v = price(row,self.edges,catalogue)
                        if v<min(full.get(k,INF),self.public.get(k,INF)):
                            reply[k] = v
                            full.pop(k,None)
        return base,ask,(parts,reply,full)


def add(clock,k,start):
    delta = elapsed(start)
    clock[k] = [a+b for a,b in zip(clock.get(k,[0,0]),delta,strict=True)]


def collect(key,arms):
    agents = arms if key in MODES else []
    return [max(vals,default=0) if k.startswith("peak_") else sum(vals)
            for k in STATS for vals in ([p.memory.stats[k] for p in agents],)]


def replay(work,key,mode,reverse,prior,clock):
    start = tick()
    order = range(7,-1,-1) if reverse else range(8)
    agents = [Local(i,w,key,mode) for i,w in enumerate(work)]
    root = Root(agents[0],key)
    states = [0]
    for w in work:
        states[0] |= w.seed
    amount = [0,0,0,0]
    controls = writes = answers = sent = 0
    add(clock,"setup",start)
    tables,owners,wire = [],[],[]
    for t in range(1,145):
        h = tick()
        base = states[-1]
        plans = [None]*8
        for i in order:
            plans[i] = agents[i].prepare(t,base)
        add(clock,"prepare",h)
        h = tick()
        root.open(t)
        agenda = sorted(q for _,q,_ in plans if q)
        for e,k,v in agenda:
            mask = root.award((e,k,v))
            agents[e%8].result((e,k,v),mask)
            for i in order:
                if i and mask>>i&1:
                    agents[i].accept(k,agents[0].public[k])
            root.sales.append([e,mask])
            a,b = transaction(e,k,v,agents[0].public[k],mask)
            controls += a
            writes += b
        bids = [row[2] for row in plans]
        up = [r[0]^base for r in plans]
        new,_,*down = combine(base,up)
        public,forward = root.merge(t,bids)
        replies = [None]*8
        for i in order:
            parts,aid,full = bids[i]
            known = agents[i].public|aid|full
            lower = {k:v for k,v in public.items() if v<known.get(k,INF)}
            replies[i] = lower
            if i:
                a,b = measure(t,work[i].edges,True,parts,aid,full,up[i])
                c,d = measure(t,work[i].edges,False,forward[i],{},lower,down[i])
                amount = [x+y for x,y in zip(amount,(a,c,b,d),strict=True)]
                answers += len(aid)
                sent += len(parts)
        add(clock,"route",h)
        h = tick()
        for i in order:
            agents[i].install(t,bids[i],forward[i],replies[i])
        add(clock,"close_date" if not t%12 else "install",h)
        check(all(a.public==public for a in agents),"same public")
        states.append(new)
        tables.append(public)
        owners.append(root.owners.copy())
        wire.append([bids,forward,replies,agenda])
    add(clock,"through_last",start)
    check(digest(states)==prior["states"] and digest(tables)==prior["prices"]
          and digest(owners)==prior["owners"] and root.sales==prior["sales"],"mesh trajectories")
    counts = prior["counts"]
    check(amount==[counts[8],counts[9],counts[4],counts[5]] and
          [sent,answers,controls,writes]==[counts[i] for i in (2,3,6,7)] and
          root.history.summary()==counts[16:] and
          [root.terminal,root.updates]==counts[14:16],"same graph and traffic")
    clock["local"] = [sum(clock[k][i] for k in ("setup","prepare","install","close_date"))
                      for i in (0,1)]
    stats = collect(mode,agents)
    return wire,stats


def trial(work,key,reverse,prior,times):
    modes = ("gate",) if key=="gate" else MODES
    result = {}
    before = None
    for mode in (reversed(modes) if reverse else modes):
        clock = {}
        wire,stats = replay(work,key,mode,reverse,prior,clock)
        times.setdefault(key+"_"+mode,[]).append(clock)
        if before is None:
            before = wire
            result["receipt"] = digest(wire)
        check(before==wire,"each proposal, request and reply")
        result[mode] = stats
    if key!="gate":
        check(result["full"][2:4]==result["dirty"][2:4]==result["sparse"][2:4],"same eligible counts")
    return result
