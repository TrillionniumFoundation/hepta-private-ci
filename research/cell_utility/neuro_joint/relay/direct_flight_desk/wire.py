"""Active keys are inferred by one trusted recipient, before address resolution."""
from ..direct_flight.simulator import check
from ..direct_flight_lookup.address import active,answer


def recover(full,answers,correction):
    check(not full.keys()&answers.keys(),"complete and reply disjoint")
    own = full|answers
    check(all(k not in own or v<own[k] for k,v in correction.items()),"strict correction")
    return own|correction


def schedule(t,learned,table,kind):
    keys = sorted(learned)
    if not keys or kind=="missing":
        return None
    raw = answer(t,[(table[k]+int(kind=="wrong"))%8 for k in keys])
    return bytes([t-1])+raw[1:] if kind=="stale" else raw


def resolve(t,final,packet,late):
    check(active(t) and final,"active")
    if packet is None or late or not packet or packet[0]!=t:
        return {},b"\xff"
    word = int.from_bytes(packet[1:],"little")
    keys = sorted(final)
    choices = [(word>>(3*j))&7 for j in range(len(keys))]
    check(packet==answer(t,choices),"address body")
    return dict(zip(keys,choices,strict=True)),bytes([t])


class Confirmation:
    """Root keeps the status. Scheduler expects one byte at a known barrier."""
    def __init__(self,delayed):
        self.delayed = delayed
        self.due = None
        self.last = 0
        self.issued = self.delivered = self.confirmed = self.terminal = 0

    def open(self,t):
        check(active(t) and self.due is None and self.last<t,"one open map")
        self.last = t
        self.due = t+int(self.delayed)
        self.issued += 1

    def accept(self,t,byte):
        check(self.due==t and byte in (bytes([self.last]),b"\xff"),"confirmation")
        self.delivered += 1
        self.confirmed += int(byte!=b"\xff")
        self.terminal += int(t%12==0)
        self.due = None

    def end(self):
        check(self.due is None and self.delivered==self.issued,"unconfirmed map")
