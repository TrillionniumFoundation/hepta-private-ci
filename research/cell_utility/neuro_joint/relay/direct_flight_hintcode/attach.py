"""Instrument the wire at each existing sender, without changing an application choice."""
from contextlib import contextmanager
from unittest.mock import patch

from ..direct_flight.simulator import check
from ..direct_flight_half import root
from ..direct_flight_hint import relay,experiment
from .codec import cost

FIELDS = ("previous","general","short","single","minute")


def register(counters,key,values):
    totals = counters[key]
    for j,v in enumerate(values):
        totals[j] += v


@contextmanager
def instrument():
    logs = {k:[] for k in (*relay.RULES[1:],"one")}

    class Audit(relay.Directed):
        def __init__(self,key):
            self.key = key
            super().__init__(key)
            self.totals = {k:[0]*5 for k in ("up","down")}
            logs[key].append(self.totals)

        def sync(self,t,cells,edges,projects,screened,catalogues,reverse):
            send,transfer = relay.send,relay.transfer

            def up(seq,h,aid,full):
                packet = send(seq,h,aid,full)
                register(self.totals,"up",cost(seq,edges,True,h,aid,full,packet[3]))
                return packet

            def down(seq,h,full):
                packet = transfer(seq,h,full)
                register(self.totals,"down",cost(seq,edges,False,h,{},full,packet[2]))
                return packet

            with patch.object(relay,"send",up),patch.object(relay,"transfer",down):
                return super().sync(t,cells,edges,projects,screened,catalogues,reverse)

    class Old(root.Router):
        def __init__(self,key):
            super().__init__(key)
            if key=="one":
                self.totals = {k:[0]*5 for k in ("up","down")}
                logs[key].append(self.totals)

        def sync(self,t,cells,edges,projects,reverse):
            if self.mode!=1:
                return super().sync(t,cells,edges,projects,reverse)
            original = root.transfer
            index = 0

            def capture(seq,h,full):
                nonlocal index
                packet = original(seq,h,full)
                direction = "up" if index<7 else "down"
                register(self.totals,direction,cost(seq,edges,False,h,{},full,packet[2]))
                index += 1
                return packet

            with patch.object(root,"transfer",capture):
                super().sync(t,cells,edges,projects,reverse)
            check(index==14,"star")

    from ..direct_flight_half import experiment as old
    with patch.object(experiment,"Directed",Audit),patch.object(old,"Router",Old):
        yield logs


def verify(row,priced,fields):
    original = dict(zip(fields,priced["counts"],strict=True))
    u,d = row["up"],row["down"]
    check(u[0]==original["half_bytes"] and d[0]==original.get("down_bytes",0),"old bytes")
    for prefix,raw,compact,eligible,minute in (u,d):
        check(prefix-raw==2*eligible and raw-compact==3*minute and
              0<=minute<=eligible,"savings")
