"""Communication-limited joint history and lexical ridge projection on all eight rotations."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from ..direct_history.system import score
from ..direct_line.dyadic import prepare
from ..direct_shrink.schedule import FIELDS,credits
from ..direct_stream.reference import panels
from ..model import check
from .exchange import REGIMES,Case,allocate
from .lock import HERE,bind


def simulate(waves,regime,method):
    histories = [[] for _ in range(8)]
    cases = [Case(i,regime) for i in range(8)]
    actual,virtual = [0]*8,[0]*8
    seen = [[0]*8 for i in range(8)]
    shared = Counter()
    for seq,blocks in enumerate(waves,1):
        begin = perf_counter_ns()
        design = [np.c_[np.ones(len(x)),x] for x,_,_ in blocks]
        shared.update(design=perf_counter_ns()-begin)
        answers = [case.predict(design) for case in cases]
        predicted = perf_counter_ns()
        y,ids = (np.concatenate(v) for v in zip(*(b[1:] for b in blocks),strict=True))
        check(np.isin(y,(0,1)).all() and ids.dtype.kind in "iu","labels and tasks")
        for i,(_,v,_) in enumerate(blocks):
            histories[i].append((design[i],v.astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in histories]
        prepared = perf_counter_ns()
        own = credits(blocks)
        priced = perf_counter_ns()
        inputs = [(a,y,None) for a,y in rows]
        orders = allocate(inputs,own,seq,seen,actual,virtual,regime)
        scheduled = perf_counter_ns()
        sources = None
        if regime!="original" and any(v.ledger[5] for v in orders):
            sources = [prepare(a,b) for a,b in rows]
        exact = perf_counter_ns()
        shared.update(append=prepared-predicted,credit=priced-prepared,scheduling=scheduled-priced,
                      integer_setup=exact-scheduled)
        for i,(case,order) in enumerate(zip(cases,orders,strict=True)):
            actual[i],virtual[i] = order.ledger[3:5]
            if order.ledger[5]:
                seen[i] = [len(v) for _,v in rows]
            case.update(answers[i],(ids,y),rows,sources,order,seq,method)
    result,timing = [],[]
    for case in cases:
        check(sum(case.cost.values())==sum(r[2] for r in case.ledger),"bill")
        scores = {name:dict(all=score(v),later=score(v[1:])) for name,v in case.outputs.items()}
        result.append(dict(ledger=case.ledger,events=case.events,methods=scores,cost=dict(case.cost)))
        timing.append(dict(base=dict(case.clock),methods=case.times))
    return result,dict(roots=timing,shared=dict(shared))


def panel(waves,previous,method):
    cases,times = {},{}
    for regime in REGIMES:
        cases[regime],times[regime] = simulate(waves,regime,method)
    for i,sample in enumerate(cases["original"]):
        prior = previous["natural"][i]
        check(sample["ledger"]==prior["ledger"],"old schedule")
        check(all(sample["methods"]["previous"][sub]==prior["methods"][method][sub]
                  for sub in ("all","later")),"old scores")
    cases["controls"] = previous["controls"]
    return cases,times


def execute(archive,args,method,loader,path):
    begin = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,old = loader(*args[:-1],Path(tmp))
        check(source==json.loads((path/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        data = dict(panels(archive,prior))
        projected = perf_counter_ns()
        check(data.keys()==old["panels"].keys() and len(data)==12,"roster")
        results,timing = {},{}
        for key,waves in data.items():
            results[key],timing[key] = panel(waves,old["panels"][key],method)
    clock = dict(total=perf_counter_ns()-begin,binding=bound-begin,projection=projected-bound,panels=timing)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,fields=FIELDS,method=method,panels=results)


if __name__=="__main__":
    print(json.dumps(execute(sys.argv[1],sys.argv[2:],"diagonal",bind,HERE),
                     sort_keys=True,separators=(",",":"),allow_nan=False))
