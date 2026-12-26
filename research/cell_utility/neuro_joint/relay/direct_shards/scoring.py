"""Compare training ownership strategies, then serialize independent inference shards."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..fit import stamp
from ..model import check
from ..teacher_transfer.scoring import group
from ..teacher_transfer.streams import ARMS,TEACHERS,inventory,target_rows
from .lock import HERE,PREVIOUS,bind
from .wire import BITS,WIDTH,batch,quantize,setup


def metrics(q,y,ids):
    return dict(brier=float(group((q-y)**2,ids).mean()),hit=float(group((q>.5)==y,ids).mean()))


def compare(p,q):
    return dict(absolute=float(np.max(abs(p-q))),flips=int(np.sum((p>.5)!=(q>.5))))


def inference(x,y,ids,beta,reference,bits):
    start = perf_counter_ns()
    cluster,distributed = setup(beta,bits)
    one,central = setup(beta,bits,True)
    timing = Counter(setup=perf_counter_ns()-start)
    direct,split = Counter(),Counter()
    pred = np.empty(len(x))
    largest = 0
    tasks = np.unique(ids)
    peak = dict(central=0,distributed=0)
    for seq,k in enumerate(tasks,1):
        ix = np.flatnonzero(ids==k)
        a = x[ix]
        start = perf_counter_ns()
        total,p,cost = batch(a,bits,cluster,seq)
        tick = perf_counter_ns()
        integer,u,raw = batch(a,bits,one,seq,True)
        end = perf_counter_ns()
        split.update(cost)
        direct.update(raw)
        timing.update(distributed=tick-start,central=end-tick)
        monolithic = quantize(np.c_[np.ones(len(a)),a],bits)@quantize(beta,bits)
        check(np.array_equal(total,integer) and np.array_equal(total,monolithic)
              and np.array_equal(p,u),"integer equality")
        check(raw["ingress"]+7*20==cost["ingress"] and
              cost["partial"]==7*(20+len(a)*WIDTH[bits]),"message accounting")
        largest = max(largest,int(np.max(abs(total))))
        peak["central"] = max(peak["central"],raw["total"])
        peak["distributed"] = max(peak["distributed"],cost["total"])
        pred[ix] = p
    return dict(rows=len(y),tasks=len(tasks),scores=metrics(pred,y,ids),drift=compare(pred,reference),
                setup=dict(central=central,distributed=distributed),peak_task=peak,
                central=dict(direct),distributed=dict(split),largest_integer=largest,
                max_integer_error=0),dict(timing)


def gates(panels):
    rows = list(panels.values())
    return dict(merge=max(v["merged"]["absolute"] for v in rows),
                removal=max(v["withdrawal"]["absolute"] for v in rows),
                average_wins=sum(v["scores"]["average"]["brier"]<v["scores"]["merged"]["brier"]
                                 for v in rows),
                fixed={str(b):dict(maximum=max(v["quantized"][str(b)]["drift"]["absolute"] for v in rows),
                                   flips=sum(v["quantized"][str(b)]["drift"]["flips"] for v in rows))
                       for b in BITS})


def score(archive,relay,reduction,compact,teacher,stack,folder):
    lock,_,prior = bind(relay,reduction,compact,teacher,stack)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(lock==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    with np.load(folder/"direct.npz",allow_pickle=False) as f:
        states = {k:f[k] for k in f.files}
    check(stamp(states)==frozen["stamp"],"state")
    previous = json.loads((PREVIOUS/"results.json").read_text())
    start = perf_counter_ns()
    panels,clock = {},{}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            panel = domain+"_"+target
            x,y,ids,_,meta = target_rows(rows[target],set())
            a = np.c_[np.ones(len(x)),x]
            for arm in ARMS:
                key = f"{panel}_{arm}"
                names = ("center","merged","average","removed","rebuilt")
                beta = {k:states[key+"_"+k] for k in names}
                prob = {k:np.clip(a@v,0.,1.) for k,v in beta.items()}
                scores = {k:metrics(p,y,ids) for k,p in prob.items()}
                old = previous["panels"][panel]["metrics"][arm]["both"]
                check(max(abs(scores["center"][k]-v) for k,v in old.items())<1e-10,"reference")
                quantized,clock[key] = {},{}
                for b in BITS:
                    quantized[str(b)],clock[key][str(b)] = inference(
                        x,y,ids,beta["merged"],prob["center"],b)
                panels[key] = dict(scores=scores,rows=meta["rows"],tasks=meta["eligible_tasks"],
                    merged=compare(prob["merged"],prob["center"]),
                    average=compare(prob["average"],prob["center"]),
                    withdrawal=compare(prob["removed"],prob["rebuilt"]),quantized=quantized)
    timing = dict(total=perf_counter_ns()-start,panels=clock,
                  fit=json.loads((folder/"train.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(timing,sort_keys=True,indent=1))
    return dict(stamp=frozen["stamp"],panels=panels,gates=gates(panels))


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
