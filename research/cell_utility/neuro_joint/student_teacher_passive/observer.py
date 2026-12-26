"""Local, one-way observation of an unchanged teacher. No call interface on the collector."""
from dataclasses import dataclass

from ..student_teacher_owner import observe as o

s,d,check = o.s,o.d,o.check
HIT,MISS = b"\x01",b"\x00"
BLIND,COLOR = b"\x02",b"\x03"
READY,FAILED,SUCCEEDED = b"\x04",b"\x05",b"\x06"
TRAJECTORY,FEEDBACK = "trajectory","feedback"
MODES = TRAJECTORY,FEEDBACK
B,S,C = range(3)
COUNT = 128


class Collector:
    def __init__(self,mode,trajectory_ok,feedback_ok):
        check(mode in MODES and trajectory_ok and (mode!=FEEDBACK or feedback_ok))
        self.mode = mode
        self.closed = False
        self.used = 0
        self.totals = bytearray(2)
        self.active = self.pending = False

    def start(self):
        check(not self.closed and not self.active and self.used<COUNT)
        self.cue,self.query,self.reads = False,None,0
        self.active = True

    def record(self,tag):
        if tag==B:
            self.totals[0] += 1
        elif tag==C:
            self.totals[1] += 1
        self.used += 1
        self.active = self.pending = False
        self.cue = self.query = self.reads = self.tag = None
        return tag

    def receive(self,packet):
        check(not self.closed and self.active)
        if self.pending:
            check(self.mode==FEEDBACK and packet in (SUCCEEDED,FAILED))
            return self.record(B if self.tag==S and packet==SUCCEEDED else self.tag)
        if packet in (HIT,MISS):
            check(self.reads<3)
            self.reads += 1
            self.cue |= packet==HIT
        elif packet in (BLIND,COLOR):
            check(self.query is None and self.reads>0)
            self.query = packet
        else:
            check(packet==READY and self.reads>0 and not (self.query==BLIND and self.cue))
            tag = C if self.cue or self.query==COLOR else B if self.query==BLIND else S
            if self.mode==TRAJECTORY:
                return self.record(tag)
            self.pending,self.tag = True,tag

    def counts(self):
        check(not self.closed and not self.active and self.used==COUNT)
        b,c = self.totals
        return b,COUNT-b-c,c

    def revoke(self):
        self.totals[:] = b"\0\0"
        self.closed = True
        self.used = 0
        self.active = self.pending = False
        self.cue = self.query = self.reads = self.tag = None


@dataclass(frozen=True)
class Observed:
    label:int
    packet:bytes
    trace:tuple
    cost:tuple


def emulate(device,collector):
    # Only the harness records a full trace for exact sufficiency checks.
    state = device.start()
    start = (state.before,state.many,state.marks)
    trace = [start]
    emissions = []
    collector.start()
    def deliver(token):
        emissions.append(token)
        return collector.receive(token)
    for _ in range(8):
        action = d.i.c.choose(state,d.i.c.FAMILY[0])
        if action>=0:
            trace.append((action,))
            label = deliver(READY)
            if collector.mode==TRAJECTORY:
                check(label is not None and not collector.active)
            else:
                check(label is None and collector.active and collector.pending)
            ok,answer,bill = device.finish(action)
            check(answer is None and bill==2*state.j+sum(state.bought))
            if collector.mode==FEEDBACK:
                trace.append((ok,))
                label = deliver(SUCCEEDED if ok else FAILED)
            check(label in (B,S,C) and not collector.active)
            costs = (ok,state.j,*state.bought,bill)
            return Observed(label,b"".join(emissions),tuple(trace),costs)
        result = device.call(action)
        trace.append((action,result))
        if action==s.z.READ:
            check(deliver(HIT if result[4] or result[5] else MISS) is None)
        elif action==s.z.QUERY:
            check(deliver(COLOR if result else BLIND) is None)
        # No item-query return is needed after detecting a positive cue.
        state = state.advance(action,result)
    raise ArithmeticError("teacher did not stop")
