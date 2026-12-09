"""Source-only sensitivity analysis of two priced priors using the retained potential outcomes."""
from collections import Counter
from decimal import Decimal
from functools import reduce
import csv
import hashlib
import io
import json
from math import gcd
from pathlib import Path
import sys
import tarfile
import numpy as np

raw=Path(sys.argv[1])
with tarfile.open(raw) as archive:
    def text(name):return archive.extractfile(name).read().decode()
    cases=json.loads(text("qualification/cases.json"));arms=json.loads(text("measurements/ordinary.json"))
    rates={r["id"].zfill(5):int(Decimal(r["rate"])*10000) for r in csv.DictReader(io.StringIO(text("qualification/county-source.tsv")),delimiter="\t")}
train=[rates[c[k]] for c in cases if c["fold"]=="train" for k in ("first","second")]
unique=sorted(set(train));grid=reduce(gcd,[b-a for a,b in zip(unique,unique[1:])]);anchor=min(train)
test=[c for c in cases if c["fold"]=="test"];totals={};per_case={}
for name in ("training_grid","training_empirical"):
    rows={}
    for c in test:
        k=c["id"];a,b=c["first"],c["second"];x=rates[a];lo=rates[b]//400*400;hi=lo+399
        stop=arms["never"][k]["choice"];paid=arms["always"][k]["choice"]
        def choose(y):
            if x==y:return min(a,b)
            return a if (x>y)==(c["direction"]=="higher") else b
        assert paid==choose(rates[b])
        grid_values=[v for v in range(lo,hi+1) if (v-anchor)%grid==0] or list(range(lo,hi+1))
        empirical=[v for v in train if lo<=v<=hi]
        support=empirical if name=="training_empirical" and empirical else grid_values
        changed=sum(choose(v)!=stop for v in support)
        read=5*changed>len(support)
        choice=paid if read else stop
        rows[k]=dict(read=read,correct=choice==paid,initial_correct=stop==paid,changed=changed,
                     support_size=len(support),used_empirical=(name=="training_empirical" and bool(empirical)))
    per_case[name]=rows
    correct=sum(r["correct"] for r in rows.values());reads=sum(r["read"] for r in rows.values())
    totals[name]=dict(correct=correct,extra=reads,utility=(correct-.2*reads)/len(test),
                      corrected=sum(r["correct"] and not r["initial_correct"] for r in rows.values()),
                      unnecessary=sum(r["read"] and r["initial_correct"] for r in rows.values()))
for name,rows in arms.items():
    before={k:arms["never"][k]["choice"]==arms["always"][k]["choice"] for k in rows}
    correct=sum(r["choice"]==arms["always"][k]["choice"] for k,r in rows.items());reads=sum(r["read"] for r in rows.values())
    totals[name]=dict(correct=correct,extra=reads,utility=(correct-.2*reads)/len(test),corrected=sum(r["read"] and not before[k] for k,r in rows.items()),unnecessary=sum(r["read"] and before[k] for k,r in rows.items()))
states=sorted({c["state"] for c in test}); draws=np.random.default_rng(8265902).integers(len(states),size=(5000,len(states)))
for name,rows in per_case.items():
    group={s:[0,0] for s in states}; wins=losses=0
    for c in test:
        k=c["id"];x=arms["learned"][k];z=rows[k]
        correct=x["choice"]==arms["always"][k]["choice"]
        delta=int(correct)-int(z["correct"])-.2*(int(x["read"])-int(z["read"]))
        group[c["state"]][0]+=delta;group[c["state"]][1]+=1;wins+=delta>0;losses+=delta<0
    nums=np.array([group[s][0] for s in states]);dens=np.array([group[s][1] for s in states])
    totals[name]["learned_minus"]={"delta":float(nums.sum()/dens.sum()),"paired_wins":wins,"paired_losses":losses,
        "state_ci95":np.percentile(nums[draws].sum(axis=1)/dens[draws].sum(axis=1),[2.5,97.5]).tolist()}
examples=[]
for c in test:
    k=c["id"];a,b=c["first"],c["second"];u=arms["learned"][k];stop=arms["never"][k]["choice"];best=arms["always"][k]["choice"]
    if u["read"] and stop!=best and len(examples)<2:
        lo=rates[b]//400*400
        examples.append(dict(case=k,state=c["state"],direction=c["direction"],first_fips=a,first_bps=rates[a],second_fips=b,initial_bin=[lo,lo+399],exact_bps=rates[b],stop_fips=stop,selected_fips=u["choice"]))
report=dict(archive_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),training_rate_grid=grid,anchor=anchor,training_rates=len(train),rows_per_policy=len(test),totals=totals,examples=examples)
Path(sys.argv[2]).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print(json.dumps(totals,sort_keys=True))
