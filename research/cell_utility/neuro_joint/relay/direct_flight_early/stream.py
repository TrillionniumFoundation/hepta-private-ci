"""The suspended buyer can still be a seller on its existing lane."""
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check
from ..direct_flight_credit.replay import update
from ..direct_flight_witness.price import Cell,INF
from ..direct_flight_half.front import offers
from ..direct_flight_hint.history import index,price
from ..direct_flight_mesh.model import Agent
from ..direct_flight_phase.command import Pending,issue,receipt
from ..direct_flight_evidence.evidence import WORD,BIT


class Buyer(Agent):
    def __init__(self,i,work,key,early):
        super().__init__(i,work,key)
        self.early = early
        self.started = None
        self.waits = []

    def confirmed(self,e):
        wall,cpu = elapsed(self.started)
        check(self.consumed==(0 if self.early else 4-e//8%4),"stopped input")
        self.waits.append([e,self.consumed,wall,cpu])
        self.started = None

    def result(self,ask,mask):
        super().result(ask,mask)
        if not self.i:
            self.confirmed(ask[0])

    def advance(self,t,base):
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
                    self.started = tick()
                    self.consumed = 0
                    ask = q.event,q.slot,q.price
                    if self.early:
                        yield ask
                        check(self.used and self.started is None,"receipt before progress")
            self.local.add(self.tape.legs[j])
            base = update(base,self.tape.facts[j])
            if self.started is not None:
                self.consumed += 1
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
        if ask and not self.early:
            yield ask
        yield base,(parts,reply,full)


def answer(local,line,t,ask,state,msg):
    state.take(msg)
    kind,e,*payload = msg
    if kind=="invite":
        local.accept(*payload)
        line.write("seller",BIT.pack(e,1))
        receipt(e,line.read(2))
        state.finish_reply(e,1)
    elif kind=="result":
        check(payload==[1],"paid")
        line.write("seller_result",WORD.pack(e))
        state.finish_reply(e)
        local.sold.append(e)
    else:
        check(kind=="decision" and ask and ask[0]==e and payload[0],"approved")
        line.write("buyer",WORD.pack(e))
        local.result(ask,payload[0])
        if getattr(local.tape,"omit_result",False):
            line.stream.close()
            raise EOFError("omitted buyer result")
        line.write("buyer_result",BIT.pack(e,1))
        receipt(e,line.read(2))
        local.confirmed(e)
        state.finish_reply(e,1)


def peer_round(local,line,t,base):
    engine = local.advance(t,base)
    first = next(engine)
    ask = first if len(first)==3 else None
    state = Pending(local.i,t,ask[0] if ask else None)
    if ask:
        line.write("buyer",issue(local.i,t,"request",*ask))
        if local.early:
            while state.buyer is not None:
                msg = line.get(t)
                check(msg[0]!="data","unexpected price correction")
                answer(local,line,t,ask,state,msg)
        first = next(engine)
    value,bids = first
    line.data(t,bids,value ^ base)
    while True:
        msg = line.get(t)
        if msg[0]!="data":
            answer(local,line,t,ask,state,msg)
            continue
        state.complete()
        _,forward,aid,lower,delta = msg
        check(not aid and local.started is None,"complete")
        local.install(t,bids,forward,lower)
        return value ^ delta


def get_data(line,t):
    msg = line.get(t)
    check(msg[0]=="data","exactly one price packet")
    return msg
