"""Exercise the existing population and independently permissioned retrieval actors."""
from collections import Counter
import os
from pathlib import Path
import sys
import time
from hepta_cells.component_types import Partition,digest
from hepta_cells.deterministic import ExactRetriever,NumericAlgorithm
from hepta_cells.lifecycle import CellOwner
from hepta_cells.numeric_choice import IntervalChoiceCell
from hepta_cells.population import CellSpec,PopulationPlan
from county import CountyCorpus,full,read,route,summarize,write

def named(corpus,base,mode,name,router):
    cases=[c for c in corpus.cases if c["fold"]=="test"]
    tables={"perc":{c["id"]:corpus.initial[c["id"]] for c in cases},
            "fetch":{c["second"]:corpus.exact[c["second"]] for c in cases},
            "select":{k:corpus.terminal[k] for c in cases for k in (c["first"],c["second"])}}
    components={k:ExactRetriever(v,digest([corpus.domain.record(),k])) for k,v in tables.items()}
    components["ctrl"]=IntervalChoiceCell(corpus.domain,digest(["numeric-choice",corpus.domain.record()]))
    for k in ("mem","pred","verify","learn"):components[k]=NumericAlgorithm("dot",digest(["schema-only",k]))
    roles={"perc":"PERC","fetch":"ACT","select":"ACT","ctrl":"CTRL"}
    specs=tuple(CellSpec(k,roles.get(k,k.upper()),"deterministic","retrieval" if k in tables else "numerical",
                         comp.identity.digest,"county.choice") for k,comp in components.items())
    plan=PopulationPlan("principal:public","county-agent",specs,max_plastic_cells=0)
    owner=CellOwner(base/(name+".sqlite"),population=plan if mode=="live" else None)
    parts={k:Partition(plan.principal_id,plan.agent_id,k,"run:"+name) for k in roles}
    def frontiers():
        return {r["partition"]:[r["sequence"],r["state"],r["remaining"]] for r in owner.db.execute("SELECT partition,sequence,state,remaining FROM cells")}
    receipts=[];counts=Counter();rows={}
    def call(role,key,payload):
        rec=owner.step(parts[role],components[role],key,payload)
        assert rec["status"]=="committed" and rec["state_applied"] is True and not rec["requires_recovery"]
        assert rec["request_id"]==key and rec["partition_digest"]==parts[role].digest and rec["identity_digest"]==components[role].identity.digest
        receipts.append(rec);counts[role]+=1
        return rec["output"]
    def fetch(role,key,obj):
        r=call(role,key,{"key":obj});assert r["found"] is True;return r["value"]
    try:
        assert owner.population_plan==plan
        if mode=="live":
            for k,p in parts.items():owner.create(p,components[k],retrieval_view={"keys":sorted(tables[k])} if k in tables else None)
        before=frontiers();start=time.monotonic_ns();initial={};obs={};decisions={}
        for c in cases:
            k=c["id"];req=fetch("perc","initial:"+k,k);initial[k]=req
            decisions[k]=call("ctrl","first:"+k,req);obs[k]=summarize(corpus.domain,req,decisions[k])
        selected=route(name,cases,obs,router)
        for c in cases:
            k=c["id"];req=initial[k];choose=obs[k]["stop"]
            if k in selected:
                target=req["observations"][1]["object_id"]
                if decisions[k]["action"]=="read_exact":assert target==decisions[k]["object_id"]
                exact=fetch("fetch","exact:"+k,target);result=call("ctrl","final:"+k,full(req,exact))
                assert result["action"]=="select";choose=result["object_id"]
            rec=fetch("select","selected:"+k,choose);assert rec["fips"]==choose
            rows[k]=dict(choice=choose,selected_record=rec,read=k in selected,state=c["state"])
        elapsed=time.monotonic_ns()-start;after=frontiers()
        if mode=="cold":assert before==after
        return dict(rows=rows,receipts=receipts,calls=dict(counts),before=before,after=after,elapsed_ns=elapsed,pid=os.getpid())
    finally:owner.close()

if __name__=="__main__":
    mode=sys.argv[1];assert mode in ("live","cold");base=Path(sys.argv[2]);corpus=CountyCorpus();router=read(base/"router.json")
    for name in ("learned",router["selected_reference"]):
        write(base/(mode+"-"+name+".json"),named(corpus,base,mode,name,router))
