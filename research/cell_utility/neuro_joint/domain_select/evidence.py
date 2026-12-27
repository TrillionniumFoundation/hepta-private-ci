"""Score only choices fixed in lock.json. No fitting routine receives an evaluation input."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import read,split,task_root,DOMAINS
from transfer_domain.freeze import TEACHERS
from ..amplitude import signals as s, optimizer as opt
from ..cadence import stream
from ..edge_replay import ticks,events
from ..native_edit import engine as en
from ..order_windows import order
from . import candidate as c,freeze

HERE=Path(__file__).parent
FILES=("lock.json","evidence.py","../native_edit/engine.cpp","../edge_replay/ticks.cpp",
       "../edge_replay/ticks.py","../cadence/stream.py","../adaptive/adaptive.rs","../adaptive/compare.py")
GATES=("bp","edit")
FIXED=("selected",*c.CONTROL)
TAGS=(*DOMAINS,"o4","gpt")
MATCHES=(("telecom","bp"),("source","lag_step"),("source","lag_task"))
REPS=4000


def held(archive,domain):
    seq,y,ids=[],[],[]
    for teacher in TEACHERS:
        keys,eps=read(archive,domain,teacher)
        allowed=set(split(keys)[1])
        records=[ep for ep in eps if task_root(domain,ep["task_id"]) in allowed
                 and ep["reward_info"]["reward"]==1]
        stories,labels,tasks=s.earlier.rows(records,domain,teacher)
        seq.extend(stories)
        y.extend(labels)
        ids.extend(tasks)
    return seq,np.asarray(y),np.asarray(ids)


class Panel:
    def __init__(self,payload,train):
        self.packets,self.y,keys=payload
        ids,self.task,self.n=np.unique(keys,return_inverse=True,return_counts=True)
        s.check(len(ids)>0 and len(keys)==len(self.y) and not set(ids)&set(train))
        self.y=2*self.y-1
        raw=np.asarray([row for p in self.packets for row in p["features"]],dtype=np.uint8)
        lengths=np.asarray([len(p["features"]) for p in self.packets])
        self.features=c.inputs(raw,lengths,c.REP)
        self.graph=None
        self.view=None

    def assign(self,binary,sources):
        if self.graph==sources:
            return
        values,_=order.transform(binary,self.packets,sources)
        for j,x in enumerate(self.features):
            s.check(np.array_equal(x,values[:,j]))
        self.view=opt.Inputs(*(values[:,j] for j in range(4)))
        self.graph=sources

    def act(self,name,p):
        if name in GATES:
            return order.predict(self.view,p)
        if name=="majority":
            return np.full(len(self.y),p[0])
        return np.sign(c.design(self.features,name.split("_")[0])@p)

    def paired(self,left,right,metric):
        rng=np.random.default_rng(24122613)
        n=len(self.n)
        draws=rng.integers(0,n,size=(REPS,n))
        gain=(left==self.y).astype(float)-(right==self.y).astype(float)
        count=np.bincount(self.task,weights=gain)
        if metric==0:
            return count[draws].sum(axis=1)/self.n[draws].sum(axis=1)
        if metric==2:
            return (count/self.n)[draws].mean(axis=1)
        totals=np.zeros(REPS)
        classes=np.zeros(REPS)
        for label in (-1,1):
            hit=np.bincount(self.task,weights=gain*(self.y==label))[draws].sum(axis=1)
            num=np.bincount(self.task,weights=self.y==label)[draws].sum(axis=1)
            totals+=hit/np.maximum(num,1)
            classes+=(num>0)
        return totals/classes


def fit(dll,tick_lib,groups,home,live,anchors,method):
    sample=c.data(groups,home,live)
    if method not in GATES:
        return c.fit(sample,method),None,None
    sessions=np.asarray([len(groups[k]) for k in live],dtype=np.int32)
    data=events.Events(sample.raw,sample.y,sample.lengths.astype(np.int32),sessions,len(anchors)).valid()
    graph=events.initial(data)
    state,_=ticks.heat(tick_lib,data.raw,data.lengths,graph.edges)
    x=ticks.channels(data.raw,data.lengths,state)
    with en.Engine(dll) as engine:
        engine.add(x,sample.y)
        p,report=stream.gate(engine,method)
    return p,events.edge_list(graph.edges),report


def fit_all(dll,tick_lib,groups,home,live,anchors,locked):
    names=FIXED+GATES
    models={}
    costs={name:[] for name in names}
    met={}
    for j in range(3):
        for name in names[3*j:]+names[:3*j]:
            model=locked["choice"] if name=="selected" else name
            begin=en.mark()
            p,source,gate=fit(dll,tick_lib,groups,home,live,anchors,model)
            costs[name].append(en.duration(begin))
            if name in models:
                s.check(np.array_equal(models[name],p))
            models[name]=p
            if model in GATES:
                met[model]=gate
                graph=source
    s.check(graph==s.earlier.edge_map(order.sequence(groups,anchors)[0]))
    s.check(abs(met["bp"]["target"]-met["edit"]["target"])<1.e-7)
    for control in c.CONTROL:
        if control==locked["choice"]:
            s.check(np.array_equal(models[control],models["selected"]))
    times={m:stream.summary(logs) for m,logs in costs.items()}
    times["charged"]={k:locked["timing"][k]+times["selected"][k] for k in stream.CLOCKS}
    return models,times,met,graph


def metrics(panels,choice,models):
    rates,actions={},{}
    for name,p in models.items():
        method=choice if name=="selected" else name
        acts={tag:panel.act(method,p) for tag,panel in panels.items()}
        actions[name]=acts
        rates[name]={tag:c.score(panel.y,panel.task,acts[tag]) for tag,panel in panels.items()}
    return rates,actions


def compare(panels,case,idx,values,actions,worst):
    outcome={}
    for group,reference in MATCHES:
        tags=DOMAINS if group=="source" else ("o4","gpt")
        a,b=values["selected"],values[reference]
        gap,tag,metric=min((a[k][j]-b[k][j],k,j) for k in tags for j in range(3))
        robust=min(min(a[k]) for k in tags)-min(min(b[k]) for k in tags)
        outcome[reference]=dict(min_gap=gap,minimum_difference=robust)
        if idx and (reference not in worst or gap<worst[reference]["gap"]):
            ci=panels[tag].paired(actions["selected"][tag],actions[reference][tag],metric)
            worst[reference]=dict(case=case,stage=idx,panel=tag,metric=c.METRICS[metric],
                                  gap=gap,interval=np.quantile(ci,[.025,.975]).tolist())
    return outcome


def measure(archive,folder,binaries):
    start=en.mark()
    lock=json.loads((HERE/"lock.json").read_bytes())
    for f,h in lock["sources"].items():
        s.check(sha256((HERE/f).read_bytes()).hexdigest()==h)
    groups,home=order.corpus(archive)
    listings=order.orders(groups,home)
    binary=binaries/"adaptive"
    s.check(sha256(binary.read_bytes()).hexdigest()=="6aa52fc79823154e6c8e41fc6b13354e62fc66e7214b8f26a7ebfc161e995746")
    panels={tag:Panel(held(archive,tag) if tag in DOMAINS else s.target(folder,tag),groups)
            for tag in TAGS}
    manifest={k:dict(steps=len(v.y),tasks=len(v.n)) for k,v in panels.items()}
    trials,worst={},{}
    with stream.backend() as (dll,build),ticks.backend() as tick_lib:
        for name in freeze.CASES:
            print("evidence",name,file=sys.stderr,flush=True)
            roster=listings[name]
            anchorset=set(roster[:15])
            records=[]
            for idx,(live,record) in enumerate(zip(freeze.paths(roster),lock["discovery"][name],strict=True)):
                anchors=[k for k in live if k in anchorset]
                s.check(record["tasks"]==len(live) and anchors==live[:len(anchors)])
                models,times,met,graph=fit_all(dll,tick_lib,groups,home,live,anchors,record)
                stamp=en.mark()
                for panel in panels.values():
                    panel.assign(binary,graph)
                rates,actions=metrics(panels,record["choice"],models)
                differences=compare(panels,name,idx,rates,actions,worst)
                elapsed=en.duration(stamp)
                records.append(dict(tasks=len(live),choice=record["choice"],rates=rates,comparison=differences,
                                    passes=differences["bp"]["min_gap"]>=-.01,
                                    times=times,gate=met,score=elapsed))
            trials[name]=records
    withdrawn=[r for batch in trials.values() for r in batch[1:]]
    sums={m:{clock:sum(r["times"][m][clock] for r in withdrawn) for clock in stream.CLOCKS}
          for m in withdrawn[0]["times"]}
    success=sum(r["passes"] for r in withdrawn)
    return dict(panels=manifest,trials=trials,worst=worst,totals=sums,meets=success,
                passes=success==12 and order.faster(sums["charged"],sums["bp"]),
                elapsed=en.duration(start),build=build,
                main_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                rust=sha256(binary.read_bytes()).hexdigest(),
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(measure(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,separators=(",",":")))
