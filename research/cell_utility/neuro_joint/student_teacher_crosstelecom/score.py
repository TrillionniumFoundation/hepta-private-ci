"""Per-task risk. Require a strict gain separately on every target teacher."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import actions as a
from ..student_teacher_crossinformation.solve import partition
from ..student_teacher_crossalerts.score import simplified

check,h,HERE = a.check,a.h,a.HERE
PRIMARY = "1/three/pure"
FIELDS = ("saving","cost","volume","op","handoff","fp","recall","op_recall",
          "handoff_recall","fp1000","wins","ties","losses","worst","best","max_fee")
ZERO = F(0)


def groups(sizes):
    # m is always the count of retail source shards. No local telecom shard is present.
    source = partition("airline")
    cohorts = {}
    for label,indices in source.items():
        mask = sum(1<<i for i in indices)
        cohorts[label] = (mask,len(indices),F(sum(sizes[i] for i in indices),len(indices)))
    return cohorts


def task(samples,configs):
    n = len(samples)
    labels = Counter(v for _,v in samples)
    values,coverage = {},{}
    for group,(mask,denom,size) in configs.items():
        counts = [[0]*4 for tag in a.RULES]
        hits = 0
        for record,y in samples:
            hits += (mask&record[-2]).bit_count()
            for i,row in enumerate(counts):
                row[y] += (mask&record[i]).bit_count()
        coverage[group] = F(hits,n*denom)
        for name,obs in zip(a.RULES,counts,strict=True):
            values[group+"/"+name] = tuple(F(v,denom) for v in obs)
    eligible = Counter(y for r,y in samples if r[-1])
    values["detail"] = tuple(F(eligible[i]) for i in range(4))
    values["always"] = tuple(F(labels[i]) for i in range(4))
    values["never"] = (ZERO,)*4
    values["local"] = (ZERO,)*4
    return n,labels,values,coverage


def column(records,key,target,total,silence):
    moved = []
    freq,op,hand,fp = ZERO,ZERO,ZERO,ZERO
    for n,_,values,_ in records:
        r,b,x,y = values[key]
        op += x
        hand += y
        fp += r+b
        freq += (x+y+r+b)/n
        moved.append((4*(x+y)-r-b)/n)
    volume = freq/len(records)
    saved = sum(moved,ZERO)/len(records)
    positive = target[2]+target[3]
    return (saved,silence-saved,volume,op,hand,fp,(op+hand)/positive if positive else None,
            op/target[2] if target[2] else None,hand/target[3] if target[3] else None,
            fp*1000/total,sum(v>0 for v in moved),moved.count(ZERO),sum(v<0 for v in moved),
            min(moved),max(moved),saved/volume if volume else None)


def evaluate(records):
    check(bool(records))
    rows = list(records.values())
    n = sum(v[0] for v in rows)
    y = sum((v[1] for v in rows),Counter())
    silent = sum(F(4*(hist[2]+hist[3]),steps) for steps,hist,_,_ in rows)/len(rows)
    measures = {k:column(rows,k,y,n,silent) for k in rows[0][2]}
    coverage = {k:sum(row[3][k] for row in rows)/len(rows) for k in rows[0][3]}
    base = measures[PRIMARY]
    gap = min((base[0]-r[0],key) for key,r in measures.items() if key!=PRIMARY)
    primary = dict(never=base[0]>0,per_task=base[13]>=0,strong=gap[0]>0,minimum=gap)
    return dict(tasks=len(rows),steps=n,labels=[y[k] for k in range(4)],
                coverage=coverage,decision=primary,metrics=measures)


def assess(samples,configs):
    tasks = {}
    for name,sets in samples.items():
        tasks[name] = {k:task(rows,configs) for k,rows in sets.items() if rows}
    retained = set.intersection(*(set(q) for q in tasks.values()))
    full,common = {},{}
    for name,data in tasks.items():
        full[name] = evaluate(data)
        shared = full[name] if len(retained)==len(data) else evaluate(
            {k:v for k,v in data.items() if k in retained})
        common[name] = {k:v for k,v in shared.items() if k!="metrics"}
        common[name]["primary"] = shared["metrics"][PRIMARY]
    status = {k:all(v["decision"][k] for v in full.values()) for k in ("never","per_task","strong")}
    return dict(full=full,common=common,overall=status)


def run(repo):
    old = (HERE/"actions.json").read_bytes()
    bind,times,records,sizes = a.run(repo)
    check(json.loads(old)==bind)
    tick = h.now()
    cohorts = groups(sizes)
    studies = {}
    for schema in a.src.SEMANTICS:
        studies[schema] = assess({k:data[schema] for k,data in records.items()},cohorts)
    out = dict(actions=sha256(old).hexdigest(),fields=FIELDS,
               bytes={k:rows[2] for k,rows in cohorts.items()},
               studies=studies,exact=sha256(json.dumps(studies,sort_keys=True,
                                  default=str,separators=(",",":")).encode()).hexdigest())
    return simplified(out),dict(actions=times,score=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
