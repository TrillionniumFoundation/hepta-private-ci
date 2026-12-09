"""Matched ordinary and real retained Cell paths for typed public observations."""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

from hepta_cells.component_types import Partition, digest
from hepta_cells.deterministic import ExactRetriever, NumericAlgorithm
from hepta_cells.lifecycle import CellOwner
from hepta_cells.numeric_choice import (
    IntervalChoiceCell, MeasurementDomain, MeasurementInterval, REQUEST_SCHEMA, decide_interval_choice)
from hepta_cells.population import CellSpec, PopulationPlan
from hepta_cells.semantic import LocalHead, LocalObjective

ROOT=Path(__file__).resolve().parent
WIDTH=10_000_000
POLICIES=("never","always","unresolved","six_geometry","six_hash","six_learned")
def write(path,data):
    path.write_text(json.dumps(data,indent=2,sort_keys=True,ensure_ascii=False)+"\n")
def object_id(name):
    return "country:"+hashlib.sha256(name.encode()).hexdigest()[:24]
def tie_key(case):
    return hashlib.sha256(("hepta-typed-six:"+case).encode()).hexdigest()


class PublicCorpus:
    def __init__(self):
        src=ROOT/"public-country-source.csv"
        self.domain=MeasurementDomain(hashlib.sha256(src.read_bytes()).hexdigest(),"resident_count","persons",1)
        with src.open() as stream:
            self.records={object_id(r["country"]):{"country":r["country"],"population":int(r["population"])} for r in csv.DictReader(stream)}
        self.tasks=json.loads((ROOT/"tasks.json").read_text())
        self.initial={};self.exact={};self.selected={}
        for t in self.tasks:
            a,b=object_id(t["exact"]),object_id(t["coarse"])
            x,y=self.records[a]["population"],self.records[b]["population"]
            lo=y//WIDTH*WIDTH;hi=lo+WIDTH-1
            self.initial[t["case_id"]]={"schema":REQUEST_SCHEMA,"direction":t["direction"],"observations":[
                MeasurementInterval(a,x,x).record(self.domain),MeasurementInterval(b,lo,hi).record(self.domain)]}
            self.exact[b]=MeasurementInterval(b,y,y).record(self.domain)
            self.selected[a]=self.records[a];self.selected[b]=self.records[b]

    def tables(self,split):
        cases=[t for t in self.tasks if t["split"]==split]
        coarse={object_id(t["coarse"]) for t in cases};all_ids=coarse|{object_id(t["exact"]) for t in cases}
        return {"perc":{t["case_id"]:self.initial[t["case_id"]] for t in cases},
                "fetch":{k:self.exact[k] for k in coarse},
                "select":{k:self.selected[k] for k in all_ids}}

    def components(self,tables):
        m={k:ExactRetriever(table,digest([self.domain.record(),k])) for k,table in tables.items()}
        m["ctrl"]=IntervalChoiceCell(self.domain,digest(["typed choice bundle",self.domain.record()]))
        # Schema requires all seven responsibilities. Four unused specs have no
        # partition and no invocation in this experiment.
        for label in ("mem","pred","verify","learn"):
            m[label]=NumericAlgorithm("dot",digest(["unused",label]))
        lineage={"perc":"PERC","fetch":"ACT","select":"ACT","ctrl":"CTRL"}
        specs=tuple(CellSpec(k,lineage.get(k,k.upper()),"deterministic",
                   "retrieval" if k in tables else "numerical",v.identity.digest,"public.choice") for k,v in m.items())
        return m,PopulationPlan("principal:public","agent:typed",specs,max_plastic_cells=0)


def features(request):
    a,b=request["observations"];x=a["lower"];lo,hi=b["lower"],b["upper"]
    position=min(2,max(-1,(x-lo)/(hi-lo)))
    return [float(lo<x<hi),position,abs(position-.5),
            1.0 if request["direction"]=="higher" else -1.0,math.log1p(hi)/25]


def upper_choice(full,initial,domain):
    old=initial["observations"];assert full["domain"]==domain.record()
    idx=next(i for i,obs in enumerate(old) if obs["object_id"]==full["object_id"])
    assert full["lower"]==full["upper"] and old[idx]["lower"]<=full["lower"]<=old[idx]["upper"]
    fresh=list(old);fresh[idx]=full
    return {**initial,"observations":fresh}


def fit_router(corpus):
    X=[];Y=[];names=[]
    for t in corpus.tasks:
        if t["split"]!="train":continue
        key=t["case_id"];init=corpus.initial[key]
        output=decide_interval_choice(corpus.domain,init)
        full=upper_choice(corpus.exact[object_id(t["coarse"])],init,corpus.domain)
        answer=decide_interval_choice(corpus.domain,full)
        fallback=output.get("midpoint_fallback",output["object_id"])
        names.append(key);X.append(features(init));Y.append(float(answer["object_id"]!=fallback))
    x=np.array(X,dtype=float);y=np.array(Y)[:,None]
    assert x.shape==(24,5) and int(y.sum())==6
    mean,sd=x.mean(axis=0),x.std(axis=0);sd[sd==0]=1
    z=(x-mean)/sd;head=LocalHead.initialize(5,1)
    objective=LocalObjective("mse",1,"would_correct")
    target=objective.targets(y,24)
    for _ in range(120):
        _,g=objective.loss_and_gradient(head.predict(z),target)
        head=head.gradient_step(z,g,.08)
    return {"ids":names,"mean":mean.tolist(),"scale":sd.tolist(),"weights":head.first.tolist(),
            "bias":head.bias.tolist(),"digest":head.digest,"train_count":24,"local_updates":120}


def routing(policy,initial,decisions,router):
    keys=list(initial)
    if policy=="never":return set()
    if policy=="always":return set(keys)
    unknown={k for k in keys if decisions[k]["action"]=="read_exact"}
    if policy=="unresolved":return unknown
    if policy=="six_hash":
        rank={k:0.0 for k in keys}
    elif policy=="six_geometry":
        rank={k:(1.0-abs(features(initial[k])[1]-.5) if k in unknown else -2.0) for k in keys}
    elif policy=="six_learned":
        head=LocalHead(np.array(router["weights"]),np.array(router["bias"]))
        assert head.digest==router["digest"]
        x=np.array([features(initial[k]) for k in keys])
        scores=head.predict((x-np.array(router["mean"]))/np.array(router["scale"]))[:,0]
        rank=dict(zip(keys,scores))
    else:raise ValueError(policy)
    return set(sorted(keys,key=lambda k:(-float(rank[k]),tie_key(k)))[:6])


def run_path(corpus,policy,router,mode,path):
    tables=corpus.tables("test")
    components,plan=corpus.components(tables)
    owner=None
    if mode!="ordinary":
        owner=CellOwner(path,population=plan if mode=="live" else None)
        assert owner.population_plan==plan
    partitions={k:Partition(plan.principal_id,plan.agent_id,k,"run:"+policy) for k in ("perc","ctrl","fetch","select")}
    if mode=="live":
        for k,part in partitions.items():
            view={"keys":sorted(tables[k])} if k in tables else None
            owner.create(part,components[k],retrieval_view=view)
    receipts=[];calls=Counter()
    def invoke(role,req,payload):
        calls[role]+=1
        if owner is None:
            if role=="ctrl":return decide_interval_choice(corpus.domain,payload)
            key=payload["key"]
            return {"found":key in tables[role],"value":tables[role].get(key)}
        part=partitions[role];comp=components[role]
        receipt=owner.step(part,comp,req,payload)
        assert receipt["identity_digest"]==comp.identity.digest and receipt["partition_digest"]==part.digest
        assert receipt["request_id"]==req and receipt["status"]=="committed" and receipt["state_applied"] is True and not receipt["requires_recovery"]
        receipts.append(receipt)
        return receipt["output"]
    def retained():
        if owner is None:return {}
        return {row["partition"]:[row["sequence"],row["remaining"],row["state"]] for row in owner.db.execute("SELECT partition,sequence,remaining,state FROM cells")}
    start=time.monotonic_ns();before=retained()
    try:
        initial={};decisions={}
        for key in sorted(tables["perc"]):
            obs=invoke("perc","initial:"+key,{"key":key});assert obs["found"]
            initial[key]=obs["value"]
            decisions[key]=invoke("ctrl","decide:"+key,initial[key])
        selected=routing(policy,initial,decisions,router);choices={}
        for key,req in initial.items():
            action=decisions[key];choice=action.get("midpoint_fallback",action["object_id"])
            if key in selected:
                target=req["observations"][1]["object_id"]
                if action["action"]=="read_exact":assert target==action["object_id"]
                out=invoke("fetch","exact:"+key,{"key":target});assert out["found"]
                final=invoke("ctrl","resolved:"+key,upper_choice(out["value"],req,corpus.domain))
                assert final["action"]=="select";choice=final["object_id"]
            terminal=invoke("select","chosen:"+key,{"key":choice})
            assert terminal["found"] and object_id(terminal["value"]["country"])==choice
            choices[key]={"object_id":choice,"record":terminal["value"],"used_exact":key in selected,
                          "first_action":action["action"],"initial_fallback":action.get("midpoint_fallback",action["object_id"])}
        after=retained();elapsed=time.monotonic_ns()-start
        if mode=="cold":assert before==after
        return {"pid":os.getpid(),"mode":mode,"policy":policy,"choices":choices,
                "calls":dict(calls),"retained_before":before,"retained_after":after,
                "receipt_digest":digest([digest(x) for x in receipts]),"receipts":receipts,
                "elapsed_ns":elapsed}
    finally:
        if owner is not None:owner.close()


def main(mode,base):
    corpus=PublicCorpus();base.mkdir(exist_ok=True)
    if mode=="fit":
        write(base/"router.json",fit_router(corpus));return
    router=json.loads((base/"router.json").read_text())
    for policy in POLICIES:
        result=run_path(corpus,policy,router,mode,base/(policy+".sqlite"))
        write(base/(mode+"-"+policy+".json"),result)
    print(mode,os.getpid(),len(POLICIES),flush=True)
if __name__=="__main__":main(sys.argv[1],Path(sys.argv[2]))
