from collections import Counter,defaultdict
from ..direct_repeated.study import check
from ..direct_cancel_graph.edges import CELLS,transfer,merge,summarize
from ..direct_cancel_sync.transport import TOPOLOGY,difference,INTERVALS


EVENTS = ("timely","late","reorder","once","outage","common")
FORMATS = ("delta","snapshot")
LINKS = tuple((t,s,e,m) for t in TOPOLOGY for s in INTERVALS for e in EVENTS for m in FORMATS)


def transmit(rows,top,epoch,failed):
    check(top in TOPOLOGY and len(rows)==8,"network")
    bill = Counter()
    def give(a,b,tag):
        bill["requests"] += 4
        if a is None or failed and b==7:
            bill["timeouts"] += 1
            return None
        values,n = transfer(a,16*epoch+tag)
        check(n==46,"length")
        bill["responses"] += 38
        bill["receipts"] += 4
        return values
    if top=="ring":
        output = [give(rows[(i-1)%8],(i-1)%8,i) for i in CELLS]
        expect = 326 if failed else 368
    else:
        work = list(rows)
        for i in reversed(CELLS[1:]):
            j = (i-1)//2
            incoming = give(work[i],i,i)
            work[j] = None if incoming is None or work[j] is None else merge([work[j],incoming])
        if work[0] is not None:
            for i in CELLS[1:]:
                j = (i-1)//2
                work[i] = give(work[j],j,8+i)
            output = [difference(x,y) for x,y in zip(work,rows,strict=True)]
        else:
            output = [None]*8
        expect = 196 if failed else 644
    bill["wire"] = sum(bill[k] for k in ("requests","responses","receipts"))
    check(bill["wire"]==expect,"bill")
    return output,bill


class Model:
    def __init__(self,fmt):
        self.fmt = fmt
        self.visible = summarize({})
        self.latest = 0
        self.seen = set()

    def apply(self,epoch,packet):
        if self.fmt=="snapshot":
            if epoch<=self.latest:
                return False
            self.visible = packet
        else:
            if epoch in self.seen:
                return False
            self.visible = merge([self.visible,packet])
            self.seen.add(epoch)
        self.latest = max(self.latest,epoch)
        return True


class Link:
    def __init__(self,top,period,event,fmt):
        self.top,self.period,self.event,self.fmt = top,period,event,fmt
        self.models = [Model(fmt) for i in CELLS]
        self.own = [summarize({}) for i in CELLS]
        self.queue = defaultdict(list)
        self.bill = Counter()
        self.expected = [[summarize({})] for i in CELLS]
        self.arrived = [set() for i in CELLS]

    def check(self,c):
        history = self.expected[c]
        actual = self.models[c]
        received = self.arrived[c]
        base = max(received,default=0)
        check(base==actual.latest,"tag")
        if self.fmt=="snapshot":
            expected = history[base]
        else:
            # Full cumulative through base, less any still-missing earlier deltas.
            missing = [difference(history[e],history[e-1]) for e in range(1,base+1) if e not in received]
            expected = difference(history[base],merge(missing))
        check(actual.visible==expected,"visible marginal")

    def finish(self,clock,own):
        if clock%self.period:
            return
        e = clock//self.period
        outgoing = [difference(a,b) for a,b in zip(own,self.own,strict=True)] if self.fmt=="delta" else own
        self.own = list(own)
        failed = self.event=="outage" or self.event=="once" and e==1
        output,fees = transmit(outgoing,self.top,e,failed)
        self.bill.update(fees)
        lag = 2 if self.event=="late" or self.event=="reorder" and e%2 else 0
        for i,packet in enumerate(output):
            donors = [(i-1)%8] if self.top=="ring" else [j for j in CELLS if j!=i]
            self.expected[i].append(merge([own[j] for j in donors]))
            if packet is None:
                self.bill["unavailable"] += 1
            elif self.event=="common" and e==1:
                self.bill["lost_after_receipt"] += 1
            else:
                self.queue[e+lag].append((e,i,packet))
        for source,i,packet in self.queue.pop(e,[]):
            check(0<source<=e,"arrival")
            self.arrived[i].add(source)
            changed = self.models[i].apply(source,packet)
            self.bill["applied"] += int(changed)
            self.bill["stale"] += int(not changed)
            self.bill["late"] += int(source!=e)
        for i in CELLS:
            self.check(i)

    def summary(self):
        pending = sum(map(len,self.queue.values()))
        gap = sum(m.visible!=h[-1] for m,h in zip(self.models,self.expected,strict=True))
        return dict(self.bill,pending=pending,final_gap=gap)
