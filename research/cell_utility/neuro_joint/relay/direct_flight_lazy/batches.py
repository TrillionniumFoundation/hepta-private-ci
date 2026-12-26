"""Order both directions within the barrier. Billing never uses the profiler."""
import gc
from sys import getsizeof
from ..direct_flight.simulator import check
from ..direct_flight.run import tick,elapsed
from ..direct_flight_shortcut.batches import Meter as Baseline,MODES
from ..direct_flight_shortcut.quick import CODECS
from ..direct_flight_ordinal.batches import Monitor
from .cache import Cache,Profile,send,read

SHORT = {"literal": CODECS["literal_fast"],"ordinal": CODECS["ordinal_fast"]}
DEMAND = ("cold","tuple","index")
VARIANTS = (*SHORT,*DEMAND)
METHODS = tuple((name,auto) for auto in (True,False) for name in VARIANTS)


def schedule(tape,reverse):
    stream = []
    check(len(tape)==1848,"frames")
    agents = range(7,0,-1) if reverse else range(1,8)
    for pos in range(0,len(tape),14):
        for direction in (0,1):
            for i in agents:
                item = tape[pos+2*(i-1)+direction]
                check(item[2]==(direction==0),"direction")
                pair = (i,0) if item[2] else (0,i)
                stream.append((*pair,item))
    return stream


def dispatch(source,recipient,item,states,methods):
    t,edges,up,parts,answers,full,mask,due = item
    if states is None:
        encode,decode = methods
        raw = encode(*item)
        result = decode(t,edges,up,raw,due)
    else:
        raw = send(t,edges,up,parts,answers,full,mask,due,states[source])
        result = read(t,edges,up,raw,due,states[recipient])
    return raw,result


def timed(stream,name,auto):
    observer = Monitor()
    check(gc.isenabled(),"collector")
    if not auto:
        gc.disable()
    gc.callbacks.append(observer)
    try:
        t = tick()
        states = None if name in SHORT else [Cache(name) for _ in range(8)]
        methods = SHORT.get(name)
        messages = [dispatch(i,j,item,states,methods) for i,j,item in stream]
        w,c = elapsed(t)
    finally:
        gc.callbacks.remove(observer)
        if not auto:
            gc.enable()
    return messages,[w,c,*observer.events,*observer.total]


def totals(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def profile(stream,name):
    # Whole first packets use real caches. Individual access times are
    # sampled on a third independent pass with profile objects.
    states = None if name in SHORT else [Cache(name) for _ in range(8)]
    first,following = [],[]
    used = set()
    for i,j,item in stream:
        if not item[5]:
            continue
        start = tick()
        raw,out = dispatch(i,j,item,states,SHORT.get(name))
        value = elapsed(start)
        check(out[2]==item[5],"first packet")
        (following if item[0] in used else first).append(value)
        used.add(item[0])
    packet = [len(first),*(totals(first) or [0,0]),max((v[0] for v in first),default=0),
              len(following),*(totals(following) or [0,0])]
    if states is None:
        return dict(packet=packet)
    profiled = [Profile(name) for _ in range(8)]
    for i,j,item in stream:
        if item[5]:
            dispatch(i,j,item,profiled,None)
    per_peer = []
    for cache in profiled:
        entries = cache.observed
        per_peer.append([len(entries),sum(r[0] for r in entries)])
    charges = [r for x in profiled for r in x.observed]
    costs = []
    for hit in (0,1):
        selected = [r for r in charges if r[0]==hit]
        costs.append([len(selected),sum(v[1] for v in selected),sum(v[2] for v in selected)])
    check(len(charges)==2*(len(first)+len(following)),"usage")
    check(name!="cold" or not costs[1][0],"no persistence")
    return dict(packet=packet,access=costs,counts=per_peer,cache_object=getsizeof(states[0]),
                single=max((r[3] for r in charges),default=0))


class Meter(Baseline):
    def record(self,events):
        t = tick()
        stream = schedule(self.tape,self.reverse)
        self.clock["order"] = elapsed(t)
        self.clock["assembly"] = self.assembly
        expected = [(tuple(sorted(p)),a,f,m) for _,_,(t,g,u,p,a,f,m,d) in stream]
        packets = {}
        for name,auto in (METHODS[::-1] if self.reverse else METHODS):
            result,clock = timed(stream,name,auto)
            self.clock[name+("_auto" if auto else "_held")] = clock
            family = "literal" if name=="literal" else "ordinal"
            raw = [v[0] for v in result]
            check(packets.setdefault(family,raw)==raw and
                  [v[1] for v in result]==expected,"equivalence")
            del raw,result
        self.clock["profile"] = {k:profile(stream,k) for k in VARIANTS}
        old = self.extract(events)
        saved = sum(map(len,packets["literal"]))-sum(map(len,packets["ordinal"]))
        row = old.copy()
        row[1] -= saved
        return dict(old=old,record=row,saved=saved,frames=len(stream),
                    prices=sum(len(x[5]) for x in self.tape),
                    mixed=sum(bool(x[5] and (x[3] or x[4])) for x in self.tape))
