from collections import Counter
import os
from pathlib import Path
import sys
import time
from hepta_cells.component_types import Partition,digest
from hepta_cells.deterministic import ExactRetriever,NumericAlgorithm
from hepta_cells.lifecycle import CellOwner
from hepta_cells.population import CellSpec,PopulationPlan
from study import Weather,OWNER_POLICIES,full,load,write

def run(w,component,out,name,mode):
    cases=[c for c in w.cases if c["fold"]=="test"]
    tables={"perc":{c["case_id"]:w.initial[c["case_id"]] for c in cases},
            "fetch":{c["second"]:w.exact[c["second"]] for c in cases},
            "act":{d:w.terminal[d] for c in cases for d in (c["first"],c["second"])}}
    comps={k:ExactRetriever(v,digest(["seattle-read",k,w.domain.record()])) for k,v in tables.items()}
    comps["ctrl"]=component
    for k in ("mem","pred","verify","learn"):comps[k]=NumericAlgorithm("dot",digest(["schema-only",k]))
    roles={"perc":"PERC","fetch":"ACT","act":"ACT","ctrl":"CTRL"}
    specs=tuple(CellSpec(k,roles.get(k,k.upper()),"deterministic","retrieval" if k in tables else "numerical",comp.identity.digest,"seattle.choice") for k,comp in comps.items())
    plan=PopulationPlan("principal:public","seattle:agent",specs,max_plastic_cells=0)
    owner=CellOwner(out/(name+".sqlite"),population=plan if mode=="live" else None);parts={k:Partition(plan.principal_id,plan.agent_id,k,"run:"+name) for k in roles};receipts=[];calls=Counter()
    def frontier():return {r["partition"]:[r["sequence"],r["remaining"],r["state"]] for r in owner.db.execute("SELECT partition,sequence,remaining,state FROM cells")}
    def invoke(role,key,payload):
        c=comps[role];p=parts[role];receipt=owner.step(p,c,key,payload)
        assert receipt["identity_digest"]==c.identity.digest and receipt["partition_digest"]==p.digest and receipt["request_id"]==key
        assert receipt["status"]=="committed" and receipt["state_applied"] is True and not receipt["requires_recovery"]
        receipts.append(receipt);calls[role]+=1;return receipt["output"]
    def fetch(role,key,obj):
        v=invoke(role,key,{"key":obj});assert v["found"];return v["value"]
    try:
        assert owner.population_plan==plan
        if mode=="live":
            for k,p in parts.items():owner.create(p,comps[k],retrieval_view={"keys":sorted(tables[k])} if k in tables else None)
        before=frontier();start=time.monotonic_ns();rows={}
        for t in cases:
            k=t["case_id"];req=fetch("perc","initial:"+k,k);d=invoke("ctrl","decision:"+k,req);stop=d["stop_object_id"];paid=d["action"]=="read_exact";which=stop
            if paid:
                exact=fetch("fetch","lookup:"+k,d["object_id"])
                d=invoke("ctrl","resolved:"+k,full(req,exact));assert d["action"]=="select";which=d["object_id"]
            record=fetch("act","chosen:"+k,which);assert record["date"]==which
            rows[k]=dict(choice=which,stop=stop,read=paid,record=record,month=t["month"])
        elapsed=time.monotonic_ns()-start;after=frontier()
        if mode=="cold":assert before==after
        return dict(rows=rows,receipts=receipts,calls=dict(calls),before=before,after=after,elapsed_ns=elapsed,pid=os.getpid())
    finally:owner.close()
if __name__=="__main__":
    mode=sys.argv[1];assert mode in ("live","cold");out=Path(sys.argv[2]);w=Weather();cells=w.build_cells(load(out/"priors.json"))
    for n in OWNER_POLICIES:write(out/(mode+"-"+n+".json"),run(w,cells[n],out,n,mode))
