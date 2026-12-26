"""A private root balance and an explicitly installed first permit."""
import socket
from ..direct_flight.simulator import check
from ..direct_flight.run import tick,elapsed
from ..direct_flight_windowcode.codec import pack
from ..direct_flight_desk.wire import recover,resolve,schedule
from ..direct_flight_desk_live.stream import read_item,Wire as Original,MissingStatus
from ..direct_flight_permit.receipt import pack as code,unpack,ordinal

RETRY = ("retry","interrupt")


class Wire(Original):
    def __init__(self,stream,i,j,work,mode):
        super().__init__(stream,i,j,work,mode)
        self.count["funds"] = [0,0]
        self.count["resend"] = [0,0]
        self.count["signal"] = [0,0]
        self.recovery = mode in RETRY
        self.cost = 30 if self.recovery else 11
        self.profile = "amount" if mode=="amount" else "permit"
        self.credit = None
        self.authorized = False
        self.continue_after = False
        self.minimum = None
        self.savings = self.requests = self.refusals = self.dropped = 0
        self.awaiting = None
        self.history = []

    def start(self):
        if self.i!=1 or self.mode=="full":
            return
        width = 2 if self.profile=="amount" else 1
        if self.local:
            raw = self.read(width)
            if self.profile=="amount":
                self.credit = int.from_bytes(raw,"big")
                self.authorized = self.credit>=self.cost
            else:
                check(raw in (b"\0",b"\1"),"initial permit")
                self.authorized = raw==b"\1"
            self.write("funds",raw)
        else:
            self.minimum = self.credit = self.work.credit
            self.authorized = self.credit>=self.cost
            value = self.credit if self.profile=="amount" else int(self.authorized)
            raw = value.to_bytes(width,"big")
            self.write("funds",raw)
            check(self.read(width)==raw,"startup echo")

    def select(self,t,prices):
        check(self.awaiting is None and self.status.due is None,"previous payment")
        width = len(pack(prices,self.work.next[t]))
        check(1<=len(prices)<=2 and width==3*len(prices),"shape")
        wanted = width==6 or self.continue_after
        if self.credit is not None:
            check(self.authorized==(self.credit>=self.cost),"affordability")
        enabled = self.authorized and wanted
        self.history.append([t,width,wanted,enabled])
        if not enabled:
            self.refusals += int(wanted)
            return False
        self.requests += 1
        self.authorized = False
        if self.credit is not None:
            self.credit -= self.cost
            if not self.local:
                self.minimum = min(self.minimum,self.credit)
        self.awaiting = t,width
        return True

    def get(self,t):
        msg = read_item(self.i,t,not self.local,self.work.edges,self.work.next[t],self.read)
        if msg[0]=="data":
            if self.status.due is not None:
                check(self.local==1 and self.status.due==t and self.awaiting,"scheduled receipt")
                try:
                    raw = self.read(1)
                except EOFError as exc:
                    raise EOFError("missing scheduler confirmation") from exc
                prev,size = self.awaiting
                z,value = unpack(self.profile,ordinal(0,prev),raw)
                if self.profile=="amount":
                    check(value<=6*size,"gross")
                    self.credit += value
                    self.authorized = self.credit>=self.cost
                else:
                    self.authorized = value
                self.continue_after = bool(z)
                self.status.accept(t,bytes([prev if z else 255]))
                self.awaiting = None
            self.ledger.accept(t)
        return msg

    def send_map(self,t,bids,public):
        if self.local!=1 or self.mode=="full" or not t%12:
            return
        _,reply,full = bids
        own = reply|full
        lower = {k:v for k,v in public.items() if k in self.work.next[t] and v<own.get(k,1<<64)}
        active = recover(full,reply,lower)
        if not active or not self.select(t,active):
            return
        start = tick()
        self.status.open(t)
        raw = schedule(t,active,self.work.tables[(t-1)//12],"next")
        check(len(raw)==2,"reply")
        self.write("map",raw)
        if self.recovery:
            try:
                marker = self.read(1)
            except EOFError as exc:
                raise EOFError("missing retry order") from exc
            check(marker==bytes([t]),"retry slot")
            self.write("resend",raw)
        self.record_time(start)

    def resolve(self,t,final):
        check(self.local==0 and self.i==1 and final,"directory")
        if not self.select(t,final):
            return {}
        start = tick()
        packet = self.read(2)
        self.questions += 1
        if self.mode=="drop" or self.recovery:
            self.dropped += 1
            packet = None
        if self.mode=="interrupt":
            self.stream.shutdown(socket.SHUT_WR)
            raise MissingStatus()
        if self.recovery:
            self.write("signal",bytes([t]))
            packet = self.read(2)
        targets,status = resolve(t,final,packet,False)
        self.continue_after = status!=b"\xff"
        check(bool(targets)==self.continue_after,"matched addresses")
        self.record_time(start)
        return targets

    def publish_credit(self,t,gross):
        if not self.awaiting:
            check(not gross,"no incomplete savings")
            return
        seq,size = self.awaiting
        check(seq==t and gross<=6*size and not self.tail,"new receipt")
        self.savings += gross
        self.credit += gross
        self.authorized = self.credit>=self.cost
        self.tail = code(self.profile,ordinal(0,t),int(self.continue_after),
                         gross,11 if self.authorized else 0)
        self.awaiting = None

    def close(self,tag):
        check(not self.awaiting,"missing permit")
        row = super().close(tag)
        row.update(credit=self.credit,authorized=self.authorized,minimum=self.minimum,
                   asks=self.requests,refused=self.refusals,gross=self.savings,
                   dropped=self.dropped,history=self.history)
        return row
