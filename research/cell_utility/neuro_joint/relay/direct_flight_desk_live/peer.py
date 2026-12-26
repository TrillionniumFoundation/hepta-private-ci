"""One-period read before publication, including the original private offer policy."""
from ..direct_flight.simulator import check,digest
from ..direct_flight.run import tick,elapsed
from ..direct_flight_credit.replay import update
from ..direct_flight_delta.codec import combine
from ..direct_flight_hint.history import index,price
from ..direct_flight_half.front import offers
from ..direct_flight_witness.price import Cell,INF
from ..direct_flight_ipc.workers import initialize
from ..direct_flight_mesh.model import Agent
from ..direct_flight_mesh.workers import settle,commands
from ..direct_flight_deadline.retire import Broker
from ..direct_flight_phase.command import issue
from .stream import Wire


class Local(Agent):
    def prepare(self,t,base):
        if t%12==1:
            self.local = Cell(self.roster)
            self.seen,self.public,self.evidence = {},{},{}
            self.known,self.used = set(),False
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
            due = self.tape.next[t]
            full = {k:v for k,v in self.local.proposals({},True).items() if v<65536 and k in due}
            for row in self.memory.screen(offers(self.local,self.edges)[0],self.edges)["past"]:
                k = row[0]
                if row not in self.known and row[-1]<=self.local.price.get(k,INF):
                    if k in self.tape.retired[t]:
                        self.known.add(row)
                    else:
                        parts = (row,)
                    break
            if self.seen:
                catalogue = index(self.local.legs)
                for k,row in self.seen.items():
                    if k in due:
                        v = price(row,self.edges,catalogue)
                        if v<full.get(k,INF):
                            reply[k] = v
                            full.pop(k,None)
        return base,ask,(parts,reply,full)


def barrier(root,lanes,t,base,value,ask,bids,mode):
    root.open(t)
    root.retired = root.local.tape.retired[t]
    root.next_window = root.local.tape.next[t]
    agenda = [ask] if ask else []
    proposals = [bids]+[None]*7
    changes = [base ^ value]+[None]*7
    for i,line in lanes.items():
        msg = line.get(t)
        if msg[0]=="request":
            agenda.append(msg[1:])
            msg = line.get(t)
        check(msg[0]=="data","upload")
        proposals[i],changes[i] = msg[1:4],msg[4]
    for request in sorted(agenda):
        settle(root,lanes,t,request)
    shared,_,*masks = combine(base,changes)
    before = root.owners.copy()
    proposed,forward = root.merge(t,proposals)
    final = {k:v for k,v in proposed.items() if k in root.next_window}
    root.owners = before|{k:root.owners[k] for k in final}
    check(not final.keys()&root.local.public.keys(),"one final price")
    destinations = {}
    for i in (1,*(k for k in lanes if k!=1),0):
        _,aid,full = proposals[i]
        known = full|aid
        lower = {k:v for k,v in final.items() if v<known.get(k,INF)
                 and (not i or not destinations or i==destinations[k] or root.owners[k]>>i&1)}
        if not i or not destinations:
            check(final==known|lower,"full recipient")
        if i:
            lanes[i].data(t,(forward[i],{},lower),masks[i])
            if i==1 and mode!="full" and final:
                destinations = lanes[1].resolve(t,final)
        else:
            root.local.install(t,bids,forward[i],lower)
            check(shared==value^masks[0],"root support")
    return shared


def node(i,work,streams,tag,mode):
    start = tick()
    lanes = {k:Wire(s,i,k,work,mode) for k,s in streams.items()}
    local = Local(i,work,"rolling2")
    root = None if i else Broker(local,"matched")
    base = initialize(lanes,i,tag,work.seed)
    times = dict(setup=elapsed(start))
    since = tick()
    states = [base]
    for t in range(1,145):
        value,ask,bids = local.prepare(t,base)
        if i:
            line = lanes[0]
            if ask:
                line.write("buyer",issue(i,t,"request",*ask))
            line.data(t,bids,value ^ base)
            base = commands(local,line,t,ask,bids,value)
            line.send_map(t,bids,local.public)
        else:
            base = barrier(root,lanes,t,base,value,ask,bids,mode)
        states.append(base)
    times["exchange"] = elapsed(since)
    since = tick()
    for ch in lanes.values():
        ch.finish()
    times["finish"] = elapsed(since)
    since = tick()
    connections = {str(k):ch.close(tag) for k,ch in lanes.items()}
    times["close"] = elapsed(since)
    times["mapping"] = [sum(ch.address_ns[j] for ch in lanes.values()) for j in (0,1)]
    report = dict(links=connections,states=digest(states),sold=local.sold,bought=local.bought,times=times)
    if root:
        report.update(sales=root.sales)
    times["service"] = elapsed(start)
    return report
