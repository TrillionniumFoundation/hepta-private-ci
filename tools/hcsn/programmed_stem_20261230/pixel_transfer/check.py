"""Independent count and optical-map checks, outside the precommitted program."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re

HERE=Path(__file__).resolve().parent
r=json.loads((HERE/"RESULTS.json").read_text())
assert hashlib.sha256((HERE/"FROZEN.json").read_bytes()).hexdigest()==r["lock_sha256"]
goals=re.findall(r'"(\d{4})"',(HERE.parent/"pixel_cell"/"Lens.java").read_text())
assert len(goals)==8
labels=list(range(10))


def trial(k,e,g):
    d=Counter(n=1,reset=1)
    if sorted(k)!=labels:
        d.update(empty=1,seen=1)
        return d
    value=""
    for i,a in enumerate(g):
        hit=k.index(int(a))
        value+=str(hit)
        if e[hit]!=int(a):
            d.update(taps=i+1,seen=i+2,residual=1)
            return d
    d.update(stores=1,taps=6,clears=1,undo=1,seen=7,empty=1,done=1)
    if value==g:
        d.update(good=1)
    else:
        d.update(falseDone=1,wrong=1)
    return d


counts=defaultdict(Counter)
maps=defaultdict(Counter)
for name,frame in r["samples"].items():
    f,pose=name.split("_")
    split="held" if int(f)>=2 else "control"
    for j,arm in enumerate(r["arms"]):
        pred=[v[j] for v in frame["predictions"]]
        for i,y in enumerate(pred):
            kind="digit" if i<10 else "symbol" if i<20 else "blank"
            counts[split,kind,arm].update(n=1,correct=int(i==y),wrong=int(i!=y and y>=0),
                                          rejected=int(y<0))
        if arm=="RAW":
            continue
        for role in ("keys","echo","both","swap"):
            if role=="swap" and pose!="base":
                continue
            k=frame["assigned"] if arm=="ASSIGN" else pred[:10]
            e=pred[:10]
            if role=="keys":
                e=labels
            if role=="echo":
                k=labels
            if role=="swap":
                perm=[1,0]+list(range(2,10))
                k=[k[d] for d in perm]
                e=[e[d] for d in perm]
            group=role+"_"+pose if role!="swap" else role
            for g in goals:
                maps[split,group,arm]+=trial(k,e,g)

for (split,kind,arm),d in counts.items():
    assert [d[k] for k in r["single_schema"]]==r["singles"][split][kind][arm]
for (split,role,arm),d in maps.items():
    assert [d[k] for k in r["schema"]]==r["tasks"][split][role][arm],(split,role,arm,d)
assert sum(v["n"] for v in maps.values())==6240
assert r["pen_distance_equal"]==840
n=0
for split,cases in r["tasks"].items():
    for case,rows in cases.items():
        if "_" in case:
            continue
        for v in rows.values():
            d=dict(zip(r["schema"],v))
            assert d["done"]==d["good"]+d["falseDone"]
            assert d["reset"]==d["n"]
            n+=d["n"]
assert n==8960
print("Verified",n,"task counts, 6240 adapted cases from static optical maps,",
      "840 isolated crops and their matched-prior distance decisions.")

# Retrospective, matched-class dominance counterexample for monotone gate rules.
dedup=json.loads((HERE/"DISJOINT.json").read_bytes())
assert dedup["same_replay_sha256"]==r["trace_sha256"]
assert dedup["retained"]==[2,3,4,5,6,8,9]
valid=r["samples"]["8_base"]
slash=r["samples"]["4_base"]
assert r["chars"][12]=="/" and valid["predictions"][7][1]==slash["predictions"][12][1]==7
assert all(x>y for x,y in zip(slash["scores"][12][:2],valid["scores"][7][:2]))
print("Lower-ranked genuine 7:",valid["scores"][7],"higher-ranked slash:",slash["scores"][12])
