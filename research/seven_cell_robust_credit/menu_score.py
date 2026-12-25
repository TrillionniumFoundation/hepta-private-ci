"""Complete each new public time series once, preserving the locked selected policy."""
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path
import json
import sys

from event_fit import ident,Targets,forward
from menu_fit import data,load,register,save,WAVES
from menu_rules import pins
from offspring_core import Native,MODES,rate,run,score
from offspring_rules import credit
from offspring_score import bill
from replay import HERE,digest,read,same


def one(args):
    image,extension,root,cache,key,locked=args
    register(key)
    api=Native(image,extension)
    fit=load(cache,key,"base")
    before=load(cache,key,"masks")["candidates"]
    x,y,info=data(root,key,"test")
    b,n=info["b"],info["n"]
    target=Targets(y)
    scale=F(fit["scale"])
    plan=fit["baseline"]["event"]
    controls={}
    for kind in MODES:
        row=fit["baseline"][kind]
        pred,costs,_,extra=forward(api,x,info,row["option"],row["weights"])
        same(ident(pred[:b]),row["prefix"],"baseline prefix")
        if extra:
            steps,raw=extra
            controls[kind]=dict(**score(target,pred,steps,scale,b,n),frames=raw)
        else:
            controls[kind]=rate(target,pred,sum(costs[b:n-4]),scale,b,n)
    table=[]
    for mask in range(256):
        rows,pred,raw=run(api,x,plan,mask)
        same(ident(rows[:b]),before[mask]["states"],"A and B trajectory")
        same(ident(pred[:b]),before[mask]["prefix"],"original prediction")
        item=dict(**score(target,pred,rows,scale,b,n),frames=raw)
        table.append(item)
    same(table[0],controls["event"],"reference")
    selected={str(m):table[m] for m in sorted(set(locked["masks"].values())|{0})}
    for k in selected:
        same(locked["states"][k],before[int(k)]["states"],"selected states")
    record=dict(candidates=table,counts=api.count,digest=ident(table))
    receipt=save(cache/(key+"_all.json"),record)
    details=dict(positions=n-b-4,clipped=info["clipped"],families=controls,masks=selected,
                 actual_calls=api.count,ceiling=receipt,
                 both=sum(F(t["bill"])<F(table[0]["bill"]) and F(p["bill"])<F(before[0]["bill"])
                          for t,p in zip(table,before,strict=True)))
    votes=credit(x,y,info,plan)
    same(votes["actions"],controls["event"]["actions"],"credit actions")
    return key,details,votes


def aggregate(frozen,tables):
    required={"event","fixed","parent_add","old"}
    if frozen["batch"]!="H":
        required|={"previous","reset","static"}
    methods=["grid",*MODES]+[name for name in frozen["rules"] if name!="inherit" and not name.startswith("order")]
    means={}
    summary={}
    def costs(key,entry):
        m=frozen["sources"][key]["masks"]
        return {q:bill(entry,m,q) for q in [*MODES,*m]}
    actual={key:costs(key,entry) for key,entry in tables.items()}
    for name in methods:
        changes=[v["inherit"]-v[name] for v in actual.values()]
        average=sum(changes)/len(changes)
        wins=sum(z<0 for z in changes)
        comp=dict(mean=float(average),worst=float(max(changes)),wins=wins,ties=changes.count(0),
                  losses=sum(z>0 for z in changes),required=name in required,met=wins>=4 and average<0)
        if name not in ("direct","every","periodic"):
            diff=actions=0
            for key,v in tables.items():
                m=frozen["sources"][key]["masks"]
                a,b=m["inherit"],m.get(name,0)
                diff+=int(a!=b)
                actions+=int(v["masks"][str(a)]["actions"]!=v["masks"][str(b)]["actions"])
            comp.update(different=diff,actions=actions)
        summary[name]=comp
    for j in frozen["compare"]:
        means[j]=sum(r["order"+str(j)] for r in actual.values())/len(actual)
    return summary,means


def main(wave,pinned,paths):
    same(digest(HERE/("menu_"+wave+"_lock.json")),pinned,"selection commitment")
    record=read("menu_"+wave+"_lock.json")
    same(record["code"],pins(),"scoring method")
    same(wave,record["batch"],"group")
    args=[[*paths,k,v] for k,v in record["sources"].items()]
    reports={}
    votes={}
    with ProcessPoolExecutor(max_workers=3) as pool:
        for name,details,evidence in pool.map(one,args):
            reports[name]=details
            votes[name]=evidence
    summary,means=aggregate(record,reports)
    next_degree=min(means,key=means.get) if wave!=WAVES[-1] else None
    return dict(batch=wave,lock=pinned,code=pins(),sources=reports,feedback=votes,comparisons=summary,
                passed=all(row["met"] for row in summary.values() if row["required"]),
                current=record["degree"],next=next_degree,
                costs={str(j):str(v) for j,v in means.items()},positions=sum(t["positions"] for t in reports.values()))


if __name__=="__main__":
    print(json.dumps(main(sys.argv[1],sys.argv[2],[Path(p).resolve() for p in sys.argv[3:]]),sort_keys=True,indent=2))
