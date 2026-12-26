"""Collect one per-deployment tape. Clock each algorithm on the same tape."""
from collections import Counter
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check
from ..direct_flight_meter.codec import SUPPORT
from ..direct_flight_windowcode.meter import Meter as Replay,MODES
from ..direct_flight_windowcode.codec import available
from .quick import CODECS


def execute(tape,reverse):
    expected = [(tuple(sorted(p)),a,f,m) for t,g,u,p,a,f,m,d in tape]
    clocks,controls = {},{}
    for name in (reversed(CODECS) if reverse else CODECS):
        send,read = CODECS[name]
        start = tick()
        packed = [send(*item) for item in tape]
        enc = elapsed(start)
        start = tick()
        decoded = [read(item[0],item[1],item[2],wire,item[7])
                   for item,wire in zip(tape,packed,strict=True)]
        dec = elapsed(start)
        check(decoded==expected,"exact fields")
        key = name.split("_")[0]
        check(controls.setdefault(key,packed)==packed,"same wire")
        clocks[name] = [*enc,*dec]
        del packed,decoded
    return controls,clocks


class Meter(Replay):
    def __init__(self,*args):
        super().__init__(*args)
        self.tape = []
        self.terminals = 0
        self.assembly = [0,0]

    def collect(self,t,up,parts,answers,full,mask,due):
        start = tick()
        if t%12:
            self.tape.append((t,self.local.edges,up,tuple(parts),dict(answers),dict(full),mask,frozenset(due)))
        else:
            check(not parts and not answers and not full,"terminal")
            self.terminals += len(SUPPORT.encode(t,mask))
        w,c = elapsed(start)
        self.assembly[0] += w
        self.assembly[1] += c

    def record(self,events):
        check(len(self.tape)==1848,"active frames")
        both,self.clock["all"] = execute(self.tape,self.reverse)
        selected = [item for item in self.tape if item[5]]
        _,self.clock["quotes"] = execute(selected,self.reverse)
        self.clock["assembly"] = self.assembly
        fields = Counter()
        empty = 0
        for j,item in enumerate(self.tape):
            t,edges,up,parts,answers,full,mask,due = item
            support = len(SUPPORT.encode(t,mask))
            fields["support"] += support
            fields["quotes"] += len(full)
            fields["frames"] += 1
            fields["single"] += int(len(full)==1)
            fields["occupied"] += int(bool(full))
            fields["mixed"] += int(bool(full and (parts or answers)))
            fields["wide"] += int(bool(full and any(
                not available(k,v) for k,v in full.items())))
            for old,name in (("literal","old"),("ordinal","new")):
                extra = len(both[old][j])-support
                fields[name] += extra
                fields[name+("_up" if up else "_down")] += extra
            empty += int(not (parts or answers or full))
        fields["support"] += self.terminals
        check(fields["occupied"]==len(selected),"selected frames")
        self.archive = fields
        return {**super().record(events),"pure":empty}
