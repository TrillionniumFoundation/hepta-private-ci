"""Public simulation audit. Raw trajectories are used only to check sufficient local projections."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import product
from time import process_time_ns

from . import likelihood as l

obs,check,p = l.obs,l.check,l.p
o,s,d = obs.o,obs.s,obs.d
MASS = 24*o.law.z.DEN**3


def flows(lookup,mode):
    table = {}
    for world,scores in lookup.items():
        collector = obs.Collector(mode,True,mode==obs.FEEDBACK)
        result = obs.emulate(s.Device(world,False),collector)
        ok,reads,q,items,bill = result.cost
        check(100*ok-bill==scores[0] and bill==2*reads+q+items)
        check(reads+q+1+int(mode==obs.FEEDBACK)==len(result.packet))
        check(collector.used==1 and not collector.active)
        table[world] = result
    return table


def identify(table,mode):
    # Verify complete paths as well as the shorter projection read by the collector.
    paths = defaultdict(set)
    ratios = defaultdict(Counter)
    for world,data in table.items():
        paths[data.trace].add(world.kind)
        ratios[data.trace][world.kind] += o.law.weights(world,(1,)*4)
    shared = F(1,16) if mode==obs.TRAJECTORY else F(1,8)
    for world,data in table.items():
        kinds = paths[data.trace]
        desired = obs.S if len(kinds)==2 else obs.B if "blind" in kinds else obs.C
        check(data.label==desired)
        if desired==obs.S:
            counts = ratios[data.trace]
            check(counts["blind"] and counts["color"]==counts["blind"]*shared)
            check(not any(emit[0] in (s.z.QUERY,) for emit in data.trace[1:] if len(emit)>1))
    check(sum(len(kinds)==2 for kinds in paths.values())==2)
    return dict(paths=len(paths),ambiguous=2,ratio=str(shared),packets=len({r.packet for r in table.values()}))


def observe(table,mode):
    expected = F(1,6) if mode==obs.TRAJECTORY else F(1,12)
    blind = [w for w,data in table.items() if w.kind=="blind"]
    check(all(table[w].label!=obs.C for w in blind))
    check(sum(table[w].label==obs.S for w in blind)==len(blind)*expected)
    check(all(v.label!=obs.B for w,v in table.items() if w.kind=="color"))
    shared = [world for world,data in table.items() if world.kind=="color" and data.label==obs.S]
    endpoints = []
    for sizes in product((1,2,3),repeat=4):
        tail = F(sum(o.law.weights(world,sizes) for world in shared),MASS)
        check(tail==F(1,12*2**sum(sizes[:3])) and tail<=F(1,96))
        endpoints.append(tail)
    return dict(vertices=len(endpoints),low=str(min(endpoints)),high=str(max(endpoints)),
                tight=endpoints.count(F(1,96)),blind=str(expected))


def replay(packet,collector):
    collector.start()
    label = None
    for token in packet:
        check(label is None)
        label = collector.receive(token)
    check(label is not None)
    return label


def bench(table,mode):
    # Cost of replay through the local API. Excludes teacher and harness execution.
    sequence = [(tuple(bytes([t]) for t in row.packet),row.label) for row in table.values()]
    extra = 0
    packs = []
    for trial in range(3):
        calls = total = starts = 0
        collect = None
        started = process_time_ns()
        for tokens,label in sequence:
            if collect is None or collect.used==obs.COUNT:
                collect = obs.Collector(mode,True,mode==obs.FEEDBACK)
                starts += 1
            check(replay(tokens,collect)==label)
            calls += len(tokens)
            total += 1
        packs.append(process_time_ns()-started)
        check(total==len(table))
        extra += total
    check(extra==3*len(table))
    return dict(events=total,local_bytes=calls,frames=calls,blocks=starts,
                data_bytes=2,progress_bytes=1,network=0),packs


def measurements(world,observed,model):
    first,second = observed
    check(first.trace==second.trace[:-1] and first.packet==second.packet[:-1] and first.cost==second.cost)
    ok,reads,q,item,bill = first.cost
    # For all rows report actual task costs. Base task operations stay separate from local observation.
    cost = dict(ok=ok,reads=reads,color=q,items=item,bill=bill)
    out = {mode:dict(cost,local_bytes=len(view.packet)) for mode,view in zip(obs.MODES,observed,strict=True)}
    for variant in o.BOTH:
        color,action,extra,points = o.intent(s.Device(world,False),variant,True)
        check(color==int(world.kind=="color") and first.trace[-1]==(action,) and points==100*ok-bill-extra)
        out[variant] = dict(cost,color=q+extra,bill=bill+extra)
    vector,(yes,nread,nq,ni) = d.op.interact(s.Device(world,False),model[0],"binary",model[1])
    check(vector[0]==100*ok-bill)
    out["reward"] = dict(ok=yes,reads=nread,color=nq,items=ni,bill=2*nread+nq+ni)
    return out


class Survey:
    def __init__(self):
        self.pop = o.law.Population()
        self.report,self.times = {},{}
        self.traces = []
        for mode in obs.MODES:
            table = flows(self.pop.lookup,mode)
            self.traces.append(table)
            wire,self.times[mode] = bench(table,mode)
            self.report[mode] = dict(capture=wire,complete=identify(table,mode),bounds=observe(table,mode))
        model = d.frozen()
        self.ledger = {w:measurements(w,[v[w] for v in self.traces],model) for w in self.pop.lookup}
        self.units = {size:self.measured(size) for size in (None,0,1,2,3)}

    def measured(self,size):
        costs = defaultdict(Counter)
        labels = defaultdict(Counter)
        total = 0
        for world,rows in self.ledger.items():
            if (world.kind=="blind")!=(size is None):
                continue
            weight = o.law.weights(world,(size,)*4)
            total += weight
            for method,row in rows.items():
                costs[method].update({k:v*weight for k,v in row.items()})
            for mode,table in zip(obs.MODES,self.traces,strict=True):
                labels[mode][table[world].label] += weight
        check(total==MASS)
        for mode,counts in labels.items():
            residual = F(0) if size is None else F(o.law.fields(size)[0,0,0],o.law.z.DEN)**3/12
            expected = l.probabilities(F(size is None),mode,residual)
            check(tuple(F(counts[j],total) for j in range(3))==expected)
        return {key:{k:F(v,total) for k,v in row.items()} for key,row in costs.items()}
