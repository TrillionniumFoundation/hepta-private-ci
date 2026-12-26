"""Combine only existing message writes. Every new byte remains counted."""
from ..direct_flight.simulator import check
from ..direct_flight.run import tick
from ..direct_flight_desk.wire import resolve
from ..direct_flight_permit_live.stream import Wire as Original

COST = {"full":0,"separate":11,"single":11,"lost":11,
        "together":13,"piece":13,"write":13,"split":21,"outage":21,"split_drop":21,"retry":30}
PAIR = ("together","piece","write")
TWO = ("split","split_drop","outage")


def choose(mode,raw):
    if mode in PAIR+TWO:
        check(len(raw)==4 and raw[:2]==raw[2:],"distinct or missing replies")
        if mode in ("write","outage"):
            return None
        if mode in ("piece","split_drop"):
            return raw[2:]
        return raw[:2]
    check(len(raw)==2,"address")
    return None if mode=="lost" else raw


class Wire(Original):
    def __init__(self,stream,i,j,work,mode):
        super().__init__(stream,i,j,work,mode)
        self.cost = COST[mode]
        self.combined = self.i==1 and mode not in ("full","separate")
        self.splice = self.ready = False

    def send(self,body):
        if not self.splice:
            return super().send(body)
        self.splice = False
        if self.local:
            extra = self.read(1)
            check(extra in (b"\x00",b"\x01"),"opening authorization")
            self.authorized = extra==b"\x01"
            self.ready = True
        else:
            self.credit = self.minimum = self.work.credit
            self.authorized = self.credit>=self.cost
            extra = bytes([int(self.authorized)])
        super().send(body+extra)

    def consume(self,kind,*args,**kwargs):
        if kind==5 and self.combined:
            check(self.local==1 and not self.ready,"recipient setup")
            self.splice = True
        return super().consume(kind,*args,**kwargs)

    def publish(self,kind,*args,**kwargs):
        if kind!=5 or not self.combined:
            return super().publish(kind,*args,**kwargs)
        check(not self.local and not self.ready,"payer setup")
        self.splice = True
        result = super().publish(kind,*args,**kwargs)
        check(not self.splice and self.read(1)==bytes([int(self.authorized)]),"opening echo")
        self.ready = True
        return result

    def start(self):
        if not self.combined:
            return super().start()
        check(self.ready and not self.splice,"incomplete opening")

    def write(self,phase,raw):
        if phase=="map" and self.mode in PAIR:
            return super().write(phase,raw+raw)
        super().write(phase,raw)
        if phase=="map" and self.mode in TWO:
            super().write("resend",raw)

    def resolve(self,t,final):
        if self.recovery:
            return super().resolve(t,final)
        check(self.local==0 and self.i==1 and final,"directory")
        if not self.select(t,final):
            return {}
        start = tick()
        raw = self.read(4 if self.mode in PAIR+TWO else 2)
        packet = choose(self.mode,raw)
        self.questions += 1
        self.dropped += int(self.mode in ("piece","split_drop","lost","write","outage"))
        targets,status = resolve(t,final,packet,False)
        self.continue_after = status!=b"\xff"
        check(bool(targets)==self.continue_after,"correct address")
        self.record_time(start)
        return targets
