"""Evaluate one already committed policy set. C is unavailable to the proposer."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from event_fit import Targets,forward,ident
from offspring_core import Native,MODES,data,rate,run,score
from offspring_rules import WAVES,credit,load_table,pin
from replay import HERE,digest,read,same


def test(api,root,cache,key,frozen):
    fit=load_table(cache,key,"base")
    choices=load_table(cache,key,"masks")["candidates"]
    x,y,info=data(root,key,"test")
    b,n=info["b"],info["n"]
    scale=F(fit["scale"])
    target=Targets(y)
    scores={}
    parent=fit["baseline"]["event"]
    before=list(api.count)
    for mode in MODES:
        plan=fit["baseline"][mode]
        pred,costs,_,extra=forward(api,x,info,plan["option"],plan["weights"])
        same(ident(pred[:b]),plan["prefix"],"unseen suffix")
        if extra:
            rows,frames=extra
            scored=score(target,pred,rows,scale,b,n)
            scores[mode]=dict(**scored,frames=frames)
        else:
            scores[mode]=rate(target,pred,sum(costs[b:n-4]),scale,b,n)
    policies={}
    for mask in sorted({0}|set(frozen["masks"].values())):
        rows,pred,frames=run(api,x,parent,mask)
        same(ident(rows[:b]),frozen["states"][str(mask)],"original B transitions")
        same(ident(pred[:b]),choices[mask]["prefix"],"original B predictions")
        actual=score(target,pred,rows,scale,b,n)
        item=dict(**actual,frames=frames)
        if mask==0:
            same(item,scores["event"],"identical parent")
        policies[str(mask)]=item
    positions=n-b-4
    evidence=credit(x,y,info,parent)
    same(evidence["actions"],scores["event"]["actions"],"same C writing decisions")
    same(evidence["observations"],scores["event"]["writes"],"coverage")
    calls=[v-u for u,v in zip(before,api.count,strict=True)]
    return dict(positions=positions,clipped=info["clipped"],families=scores,masks=policies,
                actual_calls=calls),evidence


def bill(table,masks,name):
    item=table["families"][name] if name in MODES else table["masks"][str(masks[name])]
    return F(item["bill"])


def aggregate(frozen,reports):
    controls=[k for k in frozen["rules"] if not k.startswith("prior") and k!="inherit"]
    controls.extend(["grid",*MODES])
    required={"event","fixed","early"}
    if frozen["batch"]!="E":
        required|={"previous","reset","frozen"}
    summary={}
    for other in controls:
        changes=[]
        switched=actions=predictions=0
        for key,table in reports.items():
            masks=frozen["sources"][key]["masks"]
            main=table["masks"][str(masks["inherit"])]
            if other in masks or other=="event":
                control=masks.get(other,0)
                item=table["masks"][str(control)]
                switched+=int(masks["inherit"]!=control)
                actions+=int(main["actions"]!=item["actions"])
                predictions+=int(main["prediction"]!=item["prediction"])
            changes.append(bill(table,masks,"inherit")-bill(table,masks,other))
        d=sum(changes)/len(changes)
        wins=sum(v<0 for v in changes)
        row=dict(mean=float(d),worst=float(max(changes)),wins=wins,ties=changes.count(0),losses=sum(v>0 for v in changes),
                 required=other in required,met=wins>=4 and d<0)
        if other in masks or other=="event":
            row.update(masks_changed=switched,actions_changed=actions,predictions_changed=predictions)
        summary[other]=row
    priors={j:sum(bill(report,frozen["sources"][key]["masks"],"prior"+str(j))
                  for key,report in reports.items())/len(reports) for j in frozen["candidates"]}
    return summary,priors


def main(wave,pinned,image,extension,root,cache):
    same(digest(HERE/("offspring_"+wave+"_lock.json")),pinned,"externally fixed B selection")
    frozen=read("offspring_"+wave+"_lock.json")
    same(frozen["batch"],wave,"wave")
    same(frozen["code"],pin(),"fixed scoring")
    api=Native(image,extension)
    table={}
    votes={}
    for k,entry in frozen["sources"].items():
        table[k],votes[k]=test(api,root,cache,k,entry)
    summary,candidates=aggregate(frozen,table)
    next_rule=None if wave==WAVES[-1] else min(candidates,key=candidates.get)
    return dict(batch=wave,lock=pinned,code=pin(),sources=table,feedback=votes,
                current=frozen["initial"],next=next_rule,candidates={str(j):str(v) for j,v in candidates.items()},
                comparisons=summary,passed=all(r["met"] for r in summary.values() if r["required"]),
                calls=api.count,positions=sum(t["positions"] for t in table.values()))


if __name__=="__main__":
    print(json.dumps(main(sys.argv[1],sys.argv[2],*(Path(p).resolve() for p in sys.argv[3:])),
                     indent=2,sort_keys=True))
