"""Frozen rolling forecast evaluator. Reveal one observation only after emitting a row."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

from outside_fit import BASE,TRIAL,Modules,Stream,H,Q,HERE,check,dump,hash_file,inputs,level,table,SPECS
from outside_inputs import locked,LOCK

TEST={"Hourly":"34fa4fbedbba8263e12d52f321a01235c23404d3","Weekly":"36cdf6284b397ecef9a054838630f51ffdf5cc1f"}
PRUNED="34842513d9d84c36db0c626c96bebff8e3af46217d8a6d44c7061718bf0b768b"
METHODS=(*BASE,*TRIAL,"bank","policy","common_bank","common","exact")
COLUMNS=("bank","last","ridge","season","smooth","routed","full","common","exact")


def rolling(api,g,item,branch,targets):
    center,scale=F(item["center"]),F(item["scale"])
    fit=item["fit"]
    stream=Stream(api,fit,item["history"],SPECS[g][1])
    stream.old=item["old"]
    errors=Counter()
    trace=sha256()
    clipped=changed=0
    count=0
    while count<SPECS[g][2]:
        pred=stream.predict()
        pred["bank"]=pred[item["base"]]
        pred["policy"]=pred["routed"] if item["adopt"] else pred["bank"]
        pred["common_bank"]=pred[item["common_base"]]
        pred["common"]=pred["routed"] if item["common_adopt"] else pred["common_bank"]
        u,use=branch
        now=stream.history[-1]
        z=inputs(max(-H,min(H,now)),stream.old)
        pred["exact"]=now+api.read(z,fit["d"],u) if use else pred["bank"]
        check(set(pred)==set(METHODS),"all arms")
        trace.update(dump(pred))
        changed+=int(pred["policy"]!=pred["bank"])
        target=level(next(targets),center,scale)
        clipped+=int(abs(target)>H)
        for k,v in pred.items():
            errors[k]+=(v-target)**2
        stream.reveal(target)
        count+=1
    check(next(targets,None) is None,"all labels")
    check(changed==0 or item["adopt"],"no change on refusal")
    return dict(base=item["base"],adopt=item["adopt"],common_adopt=item["common_adopt"],
                exact_adopt=branch[1],targets=count,clipped=clipped,changed=changed,
                sums=dict(errors),denom=item["denom"],forecast=trace.hexdigest())


def ratios(row):
    return {k:F(v*79,row["targets"]*row["denom"]) for k,v in row["sums"].items()}


def at(rows,k):
    n=len(rows)
    vals=[r[k] for r in rows]
    return dict(mean=float(sum(vals)/n),median=float(median(vals)),worst=float(max(vals)))


def paired(records,scaled,arm,control):
    values={s:r[arm]-r[control] for s,r in zip(records,scaled,strict=True)}
    vals=list(values.values())
    numbers=sorted(vals)
    n=len(values)
    total=sum(r[control] for r in scaled)
    return dict(wins=sum(v<0 for v in vals),ties=sum(v==0 for v in vals),losses=sum(v>0 for v in vals),
                mean=float(sum(vals)/n),median=float(median(vals)),p95=float(numbers[(95*n-1)//100]),
                worst=float(max(vals)),worst_key=max(values,key=values.get),best=float(min(vals)),
                best_key=min(values,key=values.get),fraction=float(sum(vals)/total) if total else None)


def summary(records):
    scaled=list(map(ratios,records.values()))
    adopted={s:v for s,v in records.items() if v["adopt"]}
    return dict(series=len(records),adopt=len(adopted),refuse=len(records)-len(adopted),
                alternate=sum(v["common_adopt"] for v in records.values()),
                changed=sum(v["changed"] for v in records.values()),
                targets=sum(v["targets"] for v in records.values()),clipped=sum(v["clipped"] for v in records.values()),
                bases=dict(Counter(v["base"] for v in adopted.values())),
                absolute={k:at(scaled,k) for k in METHODS},
                against={k:paired(records,scaled,"policy",k) for k in COLUMNS},
                common=paired(records,scaled,"common","common_bank"),
                exact=paired(records,scaled,"exact","bank"),
                adopted=paired(adopted,list(map(ratios,adopted.values())),"policy","bank") if adopted else None)


def gates(groups,rows):
    def total(rs,k):
        return sum(ratios(v)[k] for v in rs.values())
    policy=total(rows,"policy")
    adopted=[v for v in rows.values() if v["adopt"]]
    wins=sum(v["sums"]["policy"]<v["sums"]["bank"] for v in adopted)
    result=dict(one_percent_over_bank=100*policy<=99*total(rows,"bank"),
                one_percent_over_last=100*policy<=99*total(rows,"last"),
                coverage=20*len(adopted)>=len(rows),
                majority=2*wins>len(adopted))
    for g,rs in groups.items():
        result[g]=total(rs,"policy")<total(rs,"bank")
    return result


def evaluate(api,work,test,exact,dest):
    snapshots=locked(work)
    check(hash_file(exact)==PRUNED,"A grid")
    choices=json.loads(exact.read_bytes())
    data={}
    before={}
    for g,order in snapshots.items():
        source=test/(g+".csv")
        labels=table(source,g,TEST[g],SPECS[g][2])
        check(set(labels)==set(order),"population")
        data[g]={key:rolling(api,g,order[key],choices[key],iter(y)) for key,y in labels.items()}
        before[g]=hash_file(source)
    combined={s:v for group in data.values() for s,v in group.items()}
    check(len(combined)==773 and set(combined)==set(choices),"all rows")
    score=gates(data,combined)
    with dest.open("xb") as f:
        f.write(dump(combined))
    return dict(summary={k:summary(rows) for k,rows in {**data,"pooled":combined}.items()},
                gates=score,passed=all(score.values()),calls=dict(api.counts),details=hash_file(dest),inputs=before,
                program=hash_file(Path(__file__)),fit=LOCK,disjoint_files=True,independent_service=False)


if __name__=="__main__":
    package,credit,extension,work,test,exact,dest=(Path(s).resolve() for s in sys.argv[1:])
    api=Modules(package,credit,extension)
    try:
        print(json.dumps(evaluate(api,work,test,exact,dest),sort_keys=True,indent=2))
    finally:
        api.close()
