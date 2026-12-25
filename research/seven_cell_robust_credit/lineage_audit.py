"""Post-hoc finite-program ceilings. Independently re-score every selected prediction."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from evaluate import require
from lineage import SOURCES, compare, get, read, DELAYS, Q
from replay import digest, same


def predictions(seq,b,model):
    (a,r,c,d),w=model
    def signed(num,den):
        return int(F(num,den))
    x,y=seq[0],seq[0]
    values=[[],[]]
    for t,u in enumerate(seq):
        if t:
            x,y=(signed(1024*u+a*(x-u)+r*(y-u),1024),signed(1024*u+c*(x-u)+d*(y-u),1024))
        if t>=b:
            for j,h in enumerate(DELAYS):
                if t+h<len(seq):
                    values[j].append(u+signed(((x,y)[j]-u)*w[j],4096))
    loss=sum(F(sum((val-target)**2 for val,target in zip(head,seq[b+h:],strict=True)),
               4*len(head)*Q*Q) for h,head in zip(DELAYS,values,strict=True))
    return tuple(values[0]+values[1]),loss


def check(group,root,path):
    same(read("lineage_"+group+"_lock.json")["mask"],digest(path),"actions")
    data=json.loads(path.read_bytes())
    original=read("lineage_"+group+"_scores.json")
    rules=original["programs"]
    first=rules["inherited"]["choice"]
    second=rules["second"]["choice"]
    reset=rules["reset"]["choice"]
    selected=first if group=="E" else second
    bases={"parent":0} if group=="E" else {"inherited":first,"reset":reset}
    rows={}
    scores={}
    for name in SOURCES[group]:
        seq,meta=get(root,group,name)
        rows[name]=[]
        scores[name]=[]
        for item in data[name]:
            picks=[item["chosen"][str(k)] for k in range(16)]+[-1]
            used={k:item["candidates"][str(k)] for k in set(picks)}
            results={k:predictions(seq,meta["b"],pair) for k,pair in used.items()}
            values=[results[k][1] for k in picks]
            rows[name].append([(k,used[k],results[k][0]) for k in picks])
            scores[name].append(values)
    def variation(code,base):
        result=[]
        for i in (0,1):
            fields=[0,0,0]
            same_future=[]
            for name,panel in rows.items():
                old,new=panel[i][base],panel[i][code]
                for j in range(3):
                    fields[j]+=int(old[j]!=new[j])
                if old[2]==new[2]:
                    same_future.append(name)
            result.append(dict(different_slot=fields[0],different_parameters=fields[1],
                               different_predictions=fields[2],equal_predictions=same_future))
        return result
    for name,prior in {**bases,"fixed":3}.items():
        key=("inherited" if group=="E" else "second")+"_vs_"+name
        same(compare(scores,selected,prior),original["tests"][key],"locked comparison")
    all_comparisons={}
    for label,prior in {**bases,"fixed":3}.items():
        all_comparisons[label]=dict(measured=variation(selected,prior),
            ceiling_by_start=[max(compare(scores,k,prior)[i]["wins"] for k in range(16)) for i in (0,1)])
    tests={k:[(detail,record) for prior in bases.values() for detail,record in
              zip(variation(k,prior),compare(scores,k,prior),strict=True)] for k in range(16)}
    set_masks = [k for k,t in tests.items() if all(d["different_parameters"]>=4 for d,_ in t)]
    set_actions = [k for k,t in tests.items() if all(d["different_predictions"]>=4 for d,_ in t)]
    passed = [k for k,t in tests.items() if all(r["passed"] for _,r in t)]
    require(set(passed)<=set(set_actions)<=set(set_masks),"necessary screen")
    return dict(compared=all_comparisons,parameter_possible=set_masks,action_possible=set_actions,
                pass_all=passed,final=selected,
                distinct_streams=[[name,*[len({t[2] for t in part[:16]}) for part in panel]]
                                  for name,panel in rows.items()])


if __name__=="__main__":
    root,e,f=map(Path,sys.argv[1:])
    print(json.dumps({"E":check("E",root,e),"F":check("F",root,f)},sort_keys=True,indent=2))
