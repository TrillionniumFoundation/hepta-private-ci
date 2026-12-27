"""Check every predeclared history rule against the same complete set of controls."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_crossgatehistory import score as prior
from . import actions as a

check,h,HERE = a.check,a.h,a.HERE
PRIMARY = ("1/three","local")
Z = F(0)


def cases(traces):
    people = Counter()
    observations = []
    for _,owner,jobs in traces:
        for job in jobs:
            for event in job:
                people[owner]+=1
                decisions,lengths = event.prediction
                observations.append((owner,event.truth,decisions,lengths))
    return people,observations


def aggregate(people,observations,mask):
    n = mask.bit_count()
    per_owner = {name:[0]*len(a.RULES) for name in people}
    cases = [[0]*4 for rule in a.RULES]
    alert = {name:[0]*len(a.RULES) for name in people}
    lengths = [0]*len(a.LENGTHS)
    positive = Counter()
    for owner,y,decisions,slices in observations:
        positive[y] += 1
        for i,choices in enumerate(slices):
            lengths[i] += (mask&choices).bit_count()
        for i,proposals in enumerate(decisions):
            level = (mask&proposals).bit_count()
            per_owner[owner][i] += (4 if y>=2 else -1)*level
            cases[i][y] += level
            alert[owner][i] += level
    check(sum(lengths)==n*len(observations))
    failures = Counter(owner for owner,y,_,_ in observations if y>=2)
    silence = sum(F(4*failures[u],size) for u,size in people.items())/len(people)
    summary = {}
    for i,label in enumerate(a.RULES):
        accounts = [F(per_owner[u][i],n*size) for u,size in people.items()]
        flow = sum(F(alert[u][i],n*size) for u,size in people.items())/len(people)
        saving = sum(accounts,Z)/len(accounts)
        op,hand = [F(g,n) for g in cases[i][2:]]
        fp = F(sum(cases[i][:2]),n)
        summary[label] = dict(cost=silence-saving,saving=saving,alerts=flow,
           op=op,handoff=hand,fp=fp,fp1000=1000*fp/len(observations),
           recall=(op+hand)/(positive[2]+positive[3]),action_recall=op/positive[2],
           transfer_recall=hand/positive[3],possible_fee=saving/flow if flow else None,
           wins=sum(z>0 for z in accounts),losses=sum(z<0 for z in accounts),
           ties=accounts.count(Z),best=max(accounts),worst=min(accounts))
    coverage = {k:F(v,n*len(observations)) for k,v in zip(a.LENGTHS,lengths,strict=True)}
    return dict(lengths=coverage,policies=summary,configurations=n)


def decision(table):
    row = table[PRIMARY[0]]["policies"][PRIMARY[1]]
    value = row["saving"]
    gaps = [(value-result["saving"],label,rule)
            for label,arm in table.items() for rule,result in arm["policies"].items()
            if (label,rule)!=PRIMARY]
    same = min(g for g in gaps if g[2]=="local")
    worst = min(gaps)
    return dict(gain=value>0,households=row["worst"]>=0,
                strong=value>0 and worst[0]>0,worst_margin=worst,same_rule=same)


def evaluate(d,traces,previous,sizes):
    people,events = cases(traces)
    table = {}
    for label,indices in prior.info.partition(d).items():
        mask = sum(1<<i for i in indices)
        record = aggregate(people,events,mask)
        record["bytes"] = F(sum(sizes[i] for i in indices),len(indices))
        old = previous["policies"][label]
        for key,name in (("base","base"),("anchor","local")):
            values = record["policies"][key]
            for m in ("op","handoff","fp","cost","saving","recall","alerts","best","worst"):
                check(round(float(values[m]),10)==old[name][m])
        table[label] = record
    return dict(profiles=table,decision=decision(table),accounts=len(people),steps=len(events))


def run(repo):
    raw,clock,traces,sizes = a.run(repo)
    lock = (HERE/"actions.json").read_bytes()
    check(json.loads(lock)==raw)
    tick = h.now()
    prev = (prior.HERE/"results.json").read_bytes()
    older = json.loads(prev)["domains"]
    outputs = {d:evaluate(d,cases,older[d],sizes) for d,cases in traces.items()}
    flags = {k:all(entry["decision"][k] for entry in outputs.values())
             for k in ("gain","households","strong")}
    result = dict(lock=sha256(lock).hexdigest(),anchor=sha256(prev).hexdigest(),
                  domains=outputs,both=flags,exact=prior.prev.identity(outputs))
    return prior.s.simplified(result),dict(replay=clock,score=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    out,clock = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,sort_keys=True,indent=2),file=f)
    print(json.dumps(out,sort_keys=True,separators=(",",":")))
