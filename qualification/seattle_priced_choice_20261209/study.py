"""Finite priors and ordinary controls in a distinct source and time domain."""
from collections import Counter
import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from hepta_cells.component_types import digest
from hepta_cells.numeric_choice import MeasurementDomain, MeasurementInterval, REQUEST_SCHEMA, decide_interval_choice
from hepta_cells.priced_choice import PricedIntervalChoiceCell, ReadPrice, ValuePrior

ROOT = Path(__file__).resolve().parent
POLICIES=("never_midpoint","always_read","uniform_midpoint","empirical_midpoint","uniform_map","empirical_map","quarter_map")
OWNER_POLICIES=("uniform_midpoint","empirical_midpoint","empirical_map")
def write(p,o):p.write_text(json.dumps(o,indent=2,sort_keys=True)+"\n")
def load(p):return json.loads(p.read_text())
def quarter(date):return (int(date[5:7])-1)//3
def full(req,exact):
    a,b=req["observations"]
    assert exact["object_id"]==b["object_id"] and exact["domain"]==b["domain"] and b["lower"]<=exact["lower"]==exact["upper"]<=b["upper"]
    return {**req,"observations":[a,exact]}
class Weather:
    def __init__(self):
        src=ROOT/"weather.csv";self.domain=MeasurementDomain(sha256(src.read_bytes()).hexdigest(),"maximum_daily_temperature","degree_celsius",10)
        self.cases=load(ROOT/"cases.json");self.values={}
        with src.open() as f:
            for row in csv.DictReader(f):
                v=Decimal(row["temp_max"])*10
                assert v==v.to_integral_value()
                self.values[row["date"]]=int(v)
        self.initial={};self.exact={};self.terminal={}
        for c in self.cases:
            a,b=c["first"],c["second"];x,y=self.values[a],self.values[b];lo=80*(y//80)
            self.initial[c["case_id"]]={"schema":REQUEST_SCHEMA,"direction":c["direction"],"observations":[
                MeasurementInterval(a,x,x).record(self.domain),MeasurementInterval(b,lo,lo+79).record(self.domain)]}
            self.exact[b]=MeasurementInterval(b,y,y).record(self.domain)
            for d in (a,b):self.terminal[d]={"date":d,"max_temperature_tenths_c":self.values[d]}
    def train_priors(self):
        train=sorted({d for c in self.cases if c["fold"]=="train" for d in (c["first"],c["second"])})
        assert len(train)==288 and all(d[:4] in ("2012","2013") for d in train)
        def record(ds):
            counter=Counter(self.values[d] for d in ds)
            data=[[d,self.values[d]] for d in ds]
            return {"source_digest":digest([self.domain.record(),data]),"points":[list(x) for x in sorted(counter.items())],"n":len(ds)}
        return {"all":record(train),**{"q"+str(q):record([d for d in train if quarter(d)==q]) for q in range(4)}}
    def build_cells(self,frozen):
        uniform=ValuePrior(self.domain,digest(["uniform integer ticks",self.domain.record()]),())
        def prior(row):return ValuePrior(self.domain,row["source_digest"],tuple(tuple(x) for x in row["points"]))
        priors={"uniform":uniform,"empirical":prior(frozen["all"]),**{k:prior(v) for k,v in frozen.items() if k.startswith("q")}}
        return {name+"_"+stop:PricedIntervalChoiceCell(self.domain,digest(["one-read-bundle",self.domain.record()]),pr,ReadPrice(1,5),stop)
                for name,pr in priors.items() for stop in ("midpoint","map")}
def oracle(req,points,rule):
    a,b=req["observations"];x=a["lower"];assert x==a["upper"];lo,hi=b["lower"],b["upper"]
    first,second=a["object_id"],b["object_id"];higher=req["direction"]=="higher"
    def who(y):
        if x==y:return min(first,second)
        return first if (x>y)==higher else second
    support=[(k,v) for k,v in points if lo<=k<=hi] or [(v,1) for v in range(lo,hi+1)]
    weights={k:sum(n for y,n in support if who(y)==k) for k in (first,second)}
    if rule=="map":stop=min(weights,key=lambda k:(-weights[k],k))
    elif 2*x==lo+hi:stop=min(first,second)
    else:stop=first if (2*x>lo+hi)==higher else second
    n=sum(weights.values());read=Fraction(4,5)>Fraction(weights[stop],n)
    return stop,read
def choose_component(c,name,weather,cells):
    if name!="quarter_map":return cells.get(name)
    k="q"+str(quarter(c["first"]))+"_map";b=weather.initial[c["case_id"]]["observations"][1]
    return cells[k] if sum(n for v,n in cells[k].prior.points if b["lower"]<=v<=b["upper"])>=12 else cells["empirical_map"]
def selection(c,name,w,cells):
    key=c["case_id"];req=w.initial[key];cell=choose_component(c,name,w,cells)
    if cell:
        dec=cell.decide(req);stop,paid=oracle(req,cell.prior.points,cell.stop_rule)
        assert dec["stop_object_id"]==stop and (dec["action"]=="read_exact")==paid
    else:
        d=decide_interval_choice(w.domain,req);stop=d.get("midpoint_fallback",d["object_id"]);paid=name=="always_read"
    choice=stop
    if paid:
        resolved=full(req,w.exact[c["second"]])
        decision=cell.decide(resolved) if cell else decide_interval_choice(w.domain,resolved)
        assert decision["action"]=="select";choice=decision["object_id"]
    return dict(choice=choice,stop=stop,read=paid,record=w.terminal[choice],month=c["month"])
if __name__=="__main__":
    out=Path(sys.argv[2]);out.mkdir(exist_ok=True);w=Weather()
    if sys.argv[1]=="fit":write(out/"priors.json",w.train_priors())
    elif sys.argv[1]=="ordinary":
        cells=w.build_cells(load(out/"priors.json"))
        rows={n:{c["case_id"]:selection(c,n,w,cells) for c in w.cases if c["fold"]=="test"} for n in POLICIES}
        write(out/"ordinary.json",rows)
    else:raise ValueError(sys.argv[1])
