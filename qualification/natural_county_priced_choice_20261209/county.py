"""Common numeric observations and economically priced decisions."""
import csv
from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import numpy as np
from hepta_cells.component_types import digest
from hepta_cells.numeric_choice import MeasurementDomain,MeasurementInterval,REQUEST_SCHEMA,decide_interval_choice
from hepta_cells.semantic import LocalHead,LocalObjective

ROOT=Path(__file__).resolve().parent
PRICE=.20
WIDTH=400
REFERENCES=("never","always","unresolved","uniform")
POLICIES=(*REFERENCES,"learned","equal_hash","equal_geometry")
def read(p):return json.loads(p.read_text())
def write(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def ranking(k):return sha256(("hepta-county-rank-v1|"+k).encode()).hexdigest()
class CountyCorpus:
    def __init__(self):
        source=ROOT/"county-source.tsv"
        self.domain=MeasurementDomain(sha256(source.read_bytes()).hexdigest(),"released_unemployment_proportion","basis_points",10000)
        with source.open() as f:
            self.amount={}
            for r in csv.DictReader(f,delimiter="\t"):
                value=Decimal(r["rate"])*10000
                if value!=value.to_integral_value() or not 0<=value<=10000:raise ValueError("nonrepresentable released rate")
                self.amount[r["id"].zfill(5)]=int(value)
        self.cases=read(ROOT/"cases.json");self.initial={};self.exact={};self.terminal={}
        # Create host-owned, disjoint materialized views once from unpriced public source ingestion.
        for c in self.cases:
            a,b=c["first"],c["second"];x,y=self.amount[a],self.amount[b];lo=y//WIDTH*WIDTH
            self.initial[c["id"]]={"schema":REQUEST_SCHEMA,"direction":c["direction"],"observations":[MeasurementInterval(a,x,x).record(self.domain),MeasurementInterval(b,lo,lo+WIDTH-1).record(self.domain)]}
            self.exact[b]=MeasurementInterval(b,y,y).record(self.domain)
            for obj in (a,b):self.terminal[obj]=dict(fips=obj,rate_bps=self.amount[obj])
    def gold(self,c):
        a,b=c["first"],c["second"];x,y=self.amount[a],self.amount[b]
        if x==y:return min(a,b)
        return a if (x>y)==(c["direction"]=="higher") else b
def full(initial,exact):
    a,b=initial["observations"]
    assert exact["domain"]==b["domain"] and exact["object_id"]==b["object_id"] and b["lower"]<=exact["lower"]==exact["upper"]<=b["upper"]
    return {**initial,"observations":[a,exact]}
def summarize(domain,request,out=None):
    if out is None:out=decide_interval_choice(domain,request)
    a,b=request["observations"]
    x,lo,hi=a["lower"],b["lower"],b["upper"];assert a["upper"]==x
    stop=out.get("midpoint_fallback",out["object_id"]);unresolved=out["action"]=="read_exact"
    pos=min(2,max(-1,(x-lo)/(hi-lo)));higher=request["direction"]=="higher"
    features=[float(unresolved),pos,abs(pos-.5),1 if higher else -1,math.log1p(hi)/10]
    first=a["object_id"];second=b["object_id"];width=hi-lo+1
    if higher:count=min(width,max(0,(x if first<second else x-1)-lo+1))
    else:count=min(width,max(0,hi-(x if first<second else x+1)+1))
    changed=width-count if stop==first else count
    # Independent integer enumeration of the strong reference's complete bin.
    def winner(y):
        if x==y:return min(first,second)
        return first if (x>y)==higher else second
    assert changed==sum(winner(y)!=stop for y in range(lo,hi+1))
    if not unresolved:assert changed==0
    return dict(features=features,uniform_gain=changed/width,stop=stop,unresolved=unresolved)
def profile(corpus,fold):
    cs=[c for c in corpus.cases if c["fold"]==fold]
    return cs,{c["id"]:summarize(corpus.domain,corpus.initial[c["id"]]) for c in cs}
def ref_read(name,ob):
    return {"never":False,"always":True,"unresolved":ob["unresolved"],"uniform":ob["uniform_gain"]>PRICE}[name]
def fit(corpus):
    cs,obs=profile(corpus,"train");ks=[c["id"] for c in cs];x=np.array([obs[k]["features"] for k in ks]);y=np.array([[float(corpus.gold(c)!=obs[c["id"]]["stop"])] for c in cs])
    mean,scale=x.mean(axis=0),x.std(axis=0);scale[scale==0]=1;z=(x-mean)/scale
    obj=LocalObjective("mse",1,"corrected_by_exact_read");target=obj.targets(y,len(cs));head=LocalHead.initialize(5,1)
    for _ in range(120):
        _,g=obj.loss_and_gradient(head.predict(z),target);head=head.gradient_step(z,g,.08)
    utilities={}
    for name in REFERENCES:
        use=np.array([ref_read(name,obs[k]) for k in ks])
        utilities[name]=float(np.mean(1-y[:,0]*(1-use)-PRICE*use))
    return dict(count=len(ks),training_cases_digest=digest(ks),mean=mean.tolist(),scale=scale.tolist(),weights=head.first.tolist(),bias=head.bias.tolist(),head_digest=head.digest,training_utility=utilities,selected_reference=max(REFERENCES,key=utilities.get),price=PRICE,updates=120)
def route(name,cs,obs,router):
    ks=[c["id"] for c in cs]
    if name in REFERENCES:return {k for k in ks if ref_read(name,obs[k])}
    unknown={k for k in ks if obs[k]["unresolved"]}
    head=LocalHead(np.array(router["weights"]),np.array(router["bias"]));assert head.digest==router["head_digest"]
    preds=head.predict((np.array([obs[k]["features"] for k in ks])-router["mean"])/router["scale"])[:,0]
    learned={k for k,v in zip(ks,preds) if k in unknown and v>PRICE}
    if name=="learned":return learned
    if name=="equal_hash":return set(sorted(unknown,key=ranking)[:len(learned)])
    if name=="equal_geometry":return set(sorted(unknown,key=lambda k:(-obs[k]["uniform_gain"],ranking(k)))[:len(learned)])
    raise ValueError("unknown policy")
def ordinary(corpus,router):
    cs=[c for c in corpus.cases if c["fold"]=="test"];result={}
    for name in POLICIES:
        rows={};initial={};obs={}
        for c in cs:
            k=c["id"];initial[k]=corpus.initial[k];obs[k]=summarize(corpus.domain,initial[k])
        selected=route(name,cs,obs,router)
        for c in cs:
            k=c["id"];choose=obs[k]["stop"]
            if k in selected:
                o=decide_interval_choice(corpus.domain,full(initial[k],corpus.exact[c["second"]]))
                assert o["action"]=="select";choose=o["object_id"]
            rows[k]=dict(choice=choose,selected_record=corpus.terminal[choose],read=k in selected,state=c["state"])
        result[name]=rows
    return result
if __name__=="__main__":
    p=Path(sys.argv[2]);p.mkdir(exist_ok=True);c=CountyCorpus()
    if sys.argv[1]=="fit":write(p/"router.json",fit(c))
    elif sys.argv[1]=="ordinary":write(p/"ordinary.json",ordinary(c,read(p/"router.json")))
    else:raise ValueError("unknown phase")
