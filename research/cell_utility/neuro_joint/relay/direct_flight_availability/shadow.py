"""Recover only current prices, address expense and gross used on a successful query."""
from ..direct_flight.simulator import check
from ..direct_flight_desk.transit import Channel,Simulation as Base
from ..direct_flight_windowcode.codec import pack
from .agent import proof,play,FEES


class Trace(Channel):
    def __init__(self):
        super().__init__(1,"next")
        self.rows = []

    def step(self,t,edges,due,final,owners,delivery,forward,down,endpoint):
        before,sent = self.saved,self.sent
        super().step(t,edges,due,final,owners,delivery,forward,down,endpoint)
        if final:
            desk = delivery[1][2]
            check(pack(final,due)==pack(desk,due),"same local decision feature")
            count = 1+(3*len(final)+7)//8
            check(self.sent-sent==count,"known charge")
            self.rows.append([t,len(pack(final,due)),count,self.saved-before])


class Simulation(Base):
    def __init__(self,edges,key,reverse):
        super().__init__(edges,key,reverse)
        self.links = {(1,"next"):Trace()}

    def collect(self,events,source,old,prior,clocks):
        link = self.links[1,"next"]
        record = link.close(source["broadcast"]["record"],self.receipts,events)
        check(record==prior["methods"]["next"][0],"actual successful path")
        check(self.extract(events)==old["broadcast"]["record"],"same grants")
        full = prior["full"]
        for fee in FEES:
            for outcome,mode in ((1,"next"),(0,"late")):
                row = prior["methods"][mode][0]
                net = full[1]-row[1]+fee*(full[2]-row[2])
                counts,_ = play(link.rows,[outcome]*len(link.rows),"all",fee)
                check(counts[0]==net,"exact endpoints")
        return dict(rows=link.rows,proof=proof(link.rows))
