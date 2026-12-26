"""Eight physical root assignments with fixed owner rows, matched frames and rolling credits."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from ..direct_history.system import score,solution
from ..direct_history.wire import acknowledge
from ..direct_lexical.diagnostic import signal
from ..direct_lexical.wire import attach,broadcast,encode,restore,separate
from ..direct_personal.edit import dual,permutations
from ..direct_shards.wire import N
from ..direct_stream.protocol import SCHEDULE,start
from ..direct_stream.reference import panels
from ..model import check
from .lock import HERE,bind
from .metric import IDX,MODES,PRIMARY,estimate,reference,verify
from .schedule import FIELDS,REGIMES,credits,plans,roster


class Pathway:
    def __init__(self,root,mode):
        self.root,self.mode = root,mode
        self.shared = start().astype(float)
        self.local = [self.shared]*8
        d = len(IDX)
        self.state = np.zeros(d*(d+3)//2,"<i8")
        self.steps,self.diagnostics = [],[]
        self.times,self.cost = Counter(),Counter()

    def predict(self,design):
        t = perf_counter_ns()
        p = np.concatenate([np.clip(a@self.shared,0.,1.) for a in design])
        q = np.concatenate([np.clip(a@w,0.,1.) for a,w in zip(design,self.local,strict=True)])
        self.times["prediction"] += perf_counter_ns()-t
        return p,q

    def exchange(self,rows,order,seq):
        start_time = perf_counter_ns()
        owners = roster(self.root)
        # Signals are formed separately at each owner. Matrix estimation gets only root rows.
        vectors = []
        for j in owners:
            a,y,shuffled = rows[j]
            label = shuffled if j!=self.root and self.mode=="labels" else y
            vectors.append(signal(a,label,IDX)[0])
        formed = perf_counter_ns()
        payload = [encode(v,4) for v in vectors]
        messages = [attach(blob,payload[i],i,seq,4) for i,blob in enumerate(order.frames,1)]
        sent = perf_counter_ns()
        incoming = [restore(payload[0],4)]
        self.state += order.counts[0]
        for node,blob in enumerate(messages,1):
            h,v = separate(blob,node,seq,len(IDX),4)
            check(np.array_equal(h,order.counts[node]),"history")
            self.state += h
            incoming.append(v)
        check(int(self.state[0])==sum(len(y) for _,y,_ in rows),"admission")
        decoded = perf_counter_ns()
        h = solution(self.state,len(IDX))
        g = np.sum(incoming,axis=0)
        proposal,metric = estimate(rows[self.root][0][:,65:],int(self.state[0]),g,self.mode)
        fitted = perf_counter_ns()
        center,value,down = broadcast(h,proposal,4,seq)
        self.shared = np.zeros(N)
        self.shared[IDX],self.shared[65:] = center,value
        installed = perf_counter_ns()
        ack = acknowledge(seq)
        paid = sum(map(len,messages))
        check(paid+down+ack+SCHEDULE==order.ledger[2],"frames")
        done = perf_counter_ns()
        self.times.update(residual=formed-start_time,encode=sent-formed,decode=decoded-sent,
                          solve=fitted-decoded,distribution=installed-fitted,ack=done-installed)
        self.cost.update(upload=paid,down=down,ack=ack)
        return g,proposal,value,metric

    def finish(self,answers,labels,rows,order,seq,oracle):
        self.steps.append((*labels,*answers))
        self.cost.update(schedule=SCHEDULE)
        if order.ledger[5]:
            proof = self.exchange(rows,order,seq)
            tick = perf_counter_ns()
            self.diagnostics.append(verify(oracle,*proof))
            self.times["audit"] += perf_counter_ns()-tick
        start_time = perf_counter_ns()
        self.local = [dual(a,y,self.shared) for a,y,_ in rows]
        self.times["edit"] += perf_counter_ns()-start_time

    def result(self):
        audit = {k:[float(np.mean([r[k] for r in self.diagnostics])),
                    max(r[k] for r in self.diagnostics)] for k in
                 (self.diagnostics[0] if self.diagnostics else {})}
        return dict(all=score(self.steps),later=score(self.steps[1:]),audit=audit)


def simulate(waves,key,regime):
    paths = [{m:Pathway(root,m) for m in MODES} for root in range(8)]
    history,ledger = ([[] for _ in range(8)] for _ in range(2))
    actual,virtual = [0]*8,[0]*8
    seen = [[0]*8 for _ in range(8)]
    shared = Counter()
    pricing = [0]*8
    for seq,blocks in enumerate(waves,1):
        begin = perf_counter_ns()
        design = [np.c_[np.ones(len(x)),x] for x,_,_ in blocks]
        shared["design"] += perf_counter_ns()-begin
        answers = [{m:v.predict(design) for m,v in root.items()} for root in paths]
        predicted = perf_counter_ns()
        y,ids = (np.concatenate(v) for v in zip(*(b[1:] for b in blocks),strict=True))
        check(np.isin(y,(0,1)).all() and ids.dtype.kind in "iu","labels and tasks")
        labels = (ids,y)
        mixed = permutations(blocks,key)
        for i,(_,v,_) in enumerate(blocks):
            history[i].append((design[i],v.astype(float),mixed[i].astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in history]
        prepared = perf_counter_ns()
        own = credits(blocks)
        priced = perf_counter_ns()
        orders = plans(rows,own,seq,seen,actual,virtual,regime)
        scheduled = perf_counter_ns()
        oracle = reference(rows) if any(v.ledger[5] for v in orders) else None
        diagnosed = perf_counter_ns()
        shared.update(append=prepared-predicted,credit=priced-prepared,
                      scheduling=scheduled-priced,reference=diagnosed-scheduled)
        for i,order in enumerate(orders):
            actual[i],virtual[i] = order.ledger[3:5]
            ledger[i].append(order.ledger)
            pricing[i] += order.pricing
            if order.ledger[5]:
                seen[i] = [len(y) for _,y,_ in rows]
            for offset in range(len(MODES)):
                mode = MODES[(offset+i+seq)%len(MODES)]
                paths[i][mode].finish(answers[i][mode],labels,rows,order,seq,oracle)
    results,clock = [],[]
    for i,group in enumerate(paths):
        bill = group[PRIMARY].cost
        check(all(v.cost==bill for v in group.values()) and
              sum(bill.values())==sum(r[2] for r in ledger[i]),"same frames")
        results.append(dict(ledger=ledger[i],cost=dict(bill),
                            methods={m:v.result() for m,v in group.items()}))
        clock.append(dict(pricing=pricing[i],methods={m:dict(v.times) for m,v in group.items()}))
    return results,dict(roots=clock,shared=dict(shared))


def panel(key,waves,baseline):
    result,timing = {},{}
    for regime in REGIMES:
        result[regime],timing[regime] = simulate(waves,key,regime)
    original = result["natural"][0]
    for mode,old in (("diagonal","root"),("isotropic","isotropic")):
        locked = baseline["variants"]["first16_b4_"+old]
        check([r[:7] for r in original["ledger"]]==locked["ledger"],"previous ledger")
        check(all(original["methods"][mode][subset]==locked[subset] for subset in ("all","later")),
              "root zero")
    controls = {subset:dict(baseline["controls"][subset]["scores"],
                            history=baseline["controls"]["first16"][subset]["edited"],
                            prior_lexical=original["methods"]["diagonal"][subset]["edited"])
                for subset in ("all","later")}
    return dict(**result,controls=controls),timing


def run(archive,*args):
    begin = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,old = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        data = dict(panels(archive,prior))
        projected = perf_counter_ns()
        check(data.keys()==old["panels"].keys() and len(data)==12,"roster")
        results,timing = {},{}
        for key,waves in data.items():
            results[key],timing[key] = panel(key,waves,old["panels"][key])
    clock = dict(total=perf_counter_ns()-begin,binding=bound-begin,projection=projected-bound,panels=timing)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,fields=FIELDS,primary=PRIMARY,panels=results)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
