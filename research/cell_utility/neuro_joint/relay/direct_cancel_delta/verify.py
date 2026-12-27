from collections import Counter,defaultdict
from struct import Struct
from time import perf_counter_ns as now
from ..direct_repeated.study import check
from .native import Trial


FRAME = Struct("<IIII")
MAX = 2**32-1


def reference(msg,room):
    if len(msg)<16 or room<24:
        return 102,None
    a,b,c,kind = FRAME.unpack_from(msg)
    if not min(a,b,c) or kind>1:
        return 100,None
    if a+b+c+len(msg)-16>MAX:
        return 103,None
    data = msg[16:]
    if any(k>=3 for k in data):
        return 101,None
    return 0,tuple(v+data.count(i) for i,v in enumerate((a,b,c)))


class Bench:
    def __init__(self,functions):
        self.fns = functions
        self.costs = Counter()
        self.counts = Counter()

    def run(self,tag,initial,seq,answer):
        i = self.counts[tag]
        self.counts[tag] += 1
        self.counts[tag+"_events"] += len(seq)
        self.counts[tag+"_bytes"] += len(seq)+40
        systems = ("hia","c") if i%2 else ("c","hia")
        for code in ((0,1) if (i//2)%2 else (1,0)):
            variant = "edit" if not code else "gradient"
            t = now()
            msg = FRAME.pack(*initial,code)+bytes(seq)
            self.costs[tag+"_encode"] += now()-t
            check(reference(msg,24)==(0,answer),"independent posterior")
            t = now()
            guard = Trial(msg)
            self.costs[tag+"_marshal"] += now()-t
            for backend in systems:
                dt = guard.invoke(self.fns[backend],(0,answer))
                self.costs[tag+"_"+backend+"_"+variant] += dt
