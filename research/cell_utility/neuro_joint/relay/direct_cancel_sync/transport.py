"""Eight logical endpoints with uniform packets for all rate and content arms."""
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_graph.edges import merge,transfer,CELLS,PERIODS,summarize
from ..direct_cancel_memory.memory import TOPOLOGY


INTERVALS = (1,8,32)
CONTENTS = ("volume","status")
ARMS = ((0,"local"),)+tuple((s,k) for s in INTERVALS for k in CONTENTS)


def difference(a,b):
    delta = {p:tuple(x-y for x,y in zip(a[p],b[p],strict=True)) for p in PERIODS}
    check(all(v>=0 for row in delta.values() for v in row),"negative")
    return delta


def volume(tab):
    return {p:(sum(tab[p]),0,0) for p in PERIODS}


def restore(tab,prior):
    check(all(tab[p][1:]==(0,0) for p in PERIODS),"volume")
    return {p:tuple(F(tab[p][0]*(1+v),sum(prior[p])+3) for v in prior[p]) for p in PERIODS}


def exchange(inputs,top,mode,priors,epoch):
    check(len(inputs)==8 and top in TOPOLOGY and mode in CONTENTS,"network")
    traffic = 0
    load = [0]*8
    outgoing = list(inputs) if mode=="status" else list(map(volume,inputs))
    def send(a,b,table,j):
        nonlocal traffic
        values,n = transfer(table,16*epoch+j)
        load[a] += n
        load[b] += n
        traffic += n
        return values
    if top=="ring":
        received = [send((i-1)%8,i,outgoing[(i-1)%8],i) for i in CELLS]
        check(traffic==368,"ring")
    else:
        work = list(outgoing)
        for i in reversed(CELLS[1:]):
            parent = (i-1)//2
            work[parent] = merge([work[parent],send(i,parent,work[i],i)])
        for i in CELLS[1:]:
            parent = (i-1)//2
            work[i] = send(parent,i,work[parent],8+i)
        received = [difference(table,own) for table,own in zip(work,outgoing,strict=True)]
        check(traffic==644,"dense")
    check(sum(load)==2*traffic,"endpoint load")
    if mode=="volume":
        received = [restore(tab,prior) for tab,prior in zip(received,priors,strict=True)]
    return received,traffic,load


class Link:
    def __init__(self,tables,top,interval):
        self.top = top
        self.priors = tables
        self.interval = interval
        self.remote = {k:[summarize({}) for i in CELLS] for k in CONTENTS}
        self.bill = dict(sync=0,rounds=0,empty_senders=0,all_empty=0,load=[0]*8)
        self.last = [summarize({}) for i in CELLS]

    def finish(self,clock,own):
        if clock%self.interval:
            return
        inputs = [difference(tab,old) for tab,old in zip(own,self.last,strict=True)]
        self.last = list(own)
        empty = sum(not any(map(sum,t.values())) for t in inputs)
        self.bill["empty_senders"] += empty
        self.bill["all_empty"] += int(empty==8)
        self.bill["rounds"] += 1
        for mode in CONTENTS:
            received,size,load = exchange(inputs,self.top,mode,self.priors,clock)
            if mode=="status":
                self.bill["sync"] += size
                self.bill["load"] = [x+y for x,y in zip(self.bill["load"],load,strict=True)]
            updated = [merge([a,b]) for a,b in zip(self.remote[mode],received,strict=True)]
            self.remote[mode] = updated
        for i in CELLS:
            donors = [(i-1)%8] if self.top=="ring" else [c for c in CELLS if c!=i]
            correct = merge([own[j] for j in donors])
            check(self.remote["status"][i]==correct,"exact increment")
            check(self.remote["volume"][i]==restore(volume(correct),self.priors[i]),"exact exposure")
