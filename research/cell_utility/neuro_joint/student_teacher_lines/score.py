"""One independent target per synthetic owner. Methods and paraphrases are paired."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import log,sqrt
from pathlib import Path
import sys

from . import act as x
from ..student_teacher_lift import score as s
from prefix import encoded

u,a,p,check,HERE=x.u,x.a,x.p,x.check,x.HERE
TEACHERS=u.t.TEACHERS
MAINS=tuple(f"paired_7_{i}" for i in range(3))
SINGLES=tuple(f"paired_{1<<i}_0" for i in range(3))


def target(row,seed,index):
    kind,z=row.kind,row.requested
    check(kind in u.KINDS and sorted(row.order)==list("ABCD"))
    group="AB" if z in "AB" else "CD"
    if kind=="pair":
        wanted=z+row.excluded
    elif kind=="status":
        wanted=group
    elif kind=="plan":
        wanted="AC"
    elif kind=="hidden":
        wanted=u.draw(seed,index,"private-intent").choice(group)
    else:
        wanted=z
    positions={row.order.index(k) for k in wanted}
    check(len(wanted)==len(positions))
    return positions


def compare(counts,size,primary):
    check(sum(counts.values())==size)
    total=sum(k*v for k,v in counts.items())
    average=Q(total,3*50*size)
    data=dict(delta=str(average),wins=sum(v for k,v in counts.items() if k>0),
              ties=counts[0],losses=sum(v for k,v in counts.items() if k<0))
    if primary:
        radius=sqrt(2*log(120)/size)
        low=max(-1,float(average)-radius)
        data.update(lower=low,upper=min(1,float(average)+radius),passed=low>0)
    return data


def evaluate(locked,records,seed):
    check(sha256((seed+"\n").encode()).hexdigest()==locked["seed"])
    n=locked["samples"]
    check(n==len(records)>0)
    methods=locked["methods"]
    counts=Counter()
    aggregates=defaultdict(Counter)
    details=defaultdict(Counter)
    matches=defaultdict(Counter)
    drift=defaultdict(Counter)
    for index,row in enumerate(records):
        expected=target(row,seed,index)
        counts[row.kind]+=1
        codes=iter(row.packed)
        check(len(row.packed)==len(methods)*len(a.BUDGET)*len(u.MODES))
        previous={}
        for mode in u.MODES:
            for b in a.BUDGET:
                by_arm={}
                for method in methods:
                    decision=p.unpack(next(codes),b)
                    value=s.metrics(decision,expected,b,row.marked,False)
                    aggregates[mode,b,method].update(value)
                    by_arm[method]=s.units(value)
                    if b==3:
                        details[mode,row.kind,method].update(value)
                        if mode=="canonical":
                            previous[method]=decision
                        else:
                            before=previous[method]
                            initial=set(before.selected)==expected
                            drift[method].update(changed=int(before!=decision),
                                gained=int(not initial and value["exact"]),lost=int(initial and not value["exact"]))
                main=sum(by_arm[k] for k in MAINS)
                for tag in SINGLES:
                    difference=main-3*by_arm[tag]
                    check(difference in (-150,-100,-50,0,50,100,150))
                    matches[mode,b,tag][difference]+=1
    for key in ("profiles","details"):
        check(sum(r[key] for r in aggregates.values())==locked["usage"][key])
    def compact(bucket):
        return s.pack({k:s.summary(v) for k,v in bucket.items()},s.COLUMNS)
    totals={}
    subgroups={}
    differences={}
    for mode in u.MODES:
        for b in a.BUDGET:
            label=f"{mode}/{b}"
            totals[label]=compact({k:aggregates[mode,b,k] for k in methods})
            differences[label]={teacher:compare(matches[mode,b,k],n,mode=="canonical" and b==3)
                                for teacher,k in zip(TEACHERS,SINGLES,strict=True)}
        for kind in counts:
            subgroups[f"{mode}/{kind}"]=compact({k:details[mode,kind,k] for k in methods})
    primary=differences["canonical/3"]
    check(sum(v["trials"] for v in aggregates.values())==locked["predictions"])
    return dict(primary=primary,passed=all(v["passed"] for v in primary.values()),metrics=s.COLUMNS,
                counts=counts,totals=totals,details=subgroups,comparisons=differences,drift=drift)


def run(repo,dry=False):
    start=a.tick()
    result,records,timing=x.run(repo,dry)
    raw=(HERE/("dry.json" if dry else "actions.json")).read_bytes()
    check(json.loads(encoded(result))==json.loads(raw))
    seed=u.DRY if dry else u.parse((HERE/"seed.txt").read_bytes())
    stamp=a.tick()
    report=evaluate(result,records,seed)
    report.update(source=sha256(raw).hexdigest(),dry=dry)
    return report,dict(replay=timing,score=a.elapsed(stamp),total=a.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==3 or len(sys.argv)==4 and sys.argv[3]=="--dry")
    p.emit(*run(Path(sys.argv[2]),len(sys.argv)==4),Path(sys.argv[1]))
