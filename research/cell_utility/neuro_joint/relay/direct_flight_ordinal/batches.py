"""Conditional assembly cost, online table access, and exact wire comparisons."""
import gc
from ..direct_flight.simulator import check
from ..direct_flight.run import tick,elapsed
from ..direct_flight_shortcut.batches import Meter as Baseline,MODES
from ..direct_flight_shortcut.quick import CODECS
from .table import Table,send,read

VARIANTS = {"literal":CODECS["literal_fast"],"ordinal":CODECS["ordinal_fast"],
            "cached":(send,read)}
METHODS = tuple((name,automatic) for automatic in (True,False) for name in VARIANTS)


class Monitor:
    def __init__(self):
        self.events = [0]*3
        self.total = [0,0]

    def __call__(self,phase,info):
        if phase=="start":
            self.begin = tick()
        else:
            w,c = elapsed(self.begin)
            self.events[info["generation"]] += 1
            self.total[0] += w
            self.total[1] += c


def measure(encoder,decoder,sources,receivers,expected,automatic):
    observer = Monitor()
    check(gc.isenabled(),"automatic collection initially enabled")
    if not automatic:
        gc.disable()
    gc.callbacks.append(observer)
    try:
        start = tick()
        raw = [encoder(*item) for item in sources]
        a = elapsed(start)
        start = tick()
        output = [decoder(item[0],item[1],item[2],wire,table)
                  for item,wire,table in zip(sources,raw,receivers,strict=True)]
        b = elapsed(start)
    finally:
        gc.callbacks.remove(observer)
        if not automatic:
            gc.enable()
    check(output==expected,"received messages")
    check(automatic or observer.events==[0]*3,"disabled only in this interval")
    return raw,[*a,*b,*observer.events,*observer.total]


def prepare(tape):
    start = tick()
    windows = [(tape[i][0],tape[i][7]) for i in range(0,len(tape),14)]
    tables = {t:[Table(due) for _ in range(8)] for t,due in windows}
    creation = elapsed(start)
    check(len(tables)==132 and all(len(group)==8 for group in tables.values()),"shared clock")
    size = max(q.size() for values in tables.values() for q in values)
    src,dst,lookups = [],[],[]
    start = tick()
    for j,item in enumerate(tape):
        t,edges,up,parts,answers,full,mask,due = item
        i = 1+(j//2)%7
        check(up==(j%2==0),"paired direction")
        first,last = (i,0) if up else (0,i)
        sender,receiver = tables[t][first],tables[t][last]
        src.append((*item[:7],sender))
        dst.append(receiver)
        for k in full:
            lookups.append((sender,receiver,k))
    harness = elapsed(start)
    # Reuse exactly the observed lookup stream, including mixed frames
    # that delegate to the old parser. This diagnostic is outside timing.
    start = tick()
    check_total = sum(k for left,right,k in lookups)
    plain = elapsed(start)
    start = tick()
    restored = sum(right.keys[left.index[k]] for left,right,k in lookups)
    lookup = elapsed(start)
    check(restored==check_total and all(right.keys[left.index[k]]==k for left,right,k in lookups),
          "paired accesses")
    return src,dst,[*creation,*harness,*plain,*lookup,size,len(lookups)]


class Meter(Baseline):
    def record(self,events):
        expected = [(tuple(sorted(p)),a,f,m) for t,g,u,p,a,f,m,d in self.tape]
        ordinary = [x[7] for x in self.tape]
        sources,receivers,setup = prepare(self.tape)
        self.clock["setup"] = setup
        self.clock["assembly"] = self.assembly
        packets = {}
        for name,automatic in (METHODS[::-1] if self.reverse else METHODS):
            src,dst = (sources,receivers) if name=="cached" else (self.tape,ordinary)
            raw,clock = measure(*VARIANTS[name],src,dst,expected,automatic)
            family = "literal" if name=="literal" else "ordinal"
            check(packets.setdefault(family,raw)==raw,"identical within format")
            self.clock[name+("_auto" if automatic else "_held")] = clock
            del raw
        old = self.extract(events)
        before,after = (sum(map(len,packets[k])) for k in ("literal","ordinal"))
        saved = before-after
        check(saved>=0,"nonincreasing bill")
        row = old.copy()
        row[1] -= saved
        return dict(old=old,record=row,saved=saved,frames=len(self.tape),
                    prices=sum(len(x[5]) for x in self.tape),
                    mixed=sum(bool(x[5] and (x[3] or x[4])) for x in self.tape))
