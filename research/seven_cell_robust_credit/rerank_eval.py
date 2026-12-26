"""Evaluate nested sets for the same fitted trees. No tuning on C."""
from collections import Counter,defaultdict
import json
import os
from pathlib import Path
import sys

from rerank_fit import PLAN,GATE,actions,source
from mixed_source import HERE,check,digest,dump,pin
from quarter_bare import mapped
from stack_live import Stack
from trace_source import rows
from trace_state import Tree
from dialogue_credit import apply_tree

FAMILIES=("pair","exact")
KEYS=tuple(f"{family}{g}" for family in FAMILIES for g in range(3))


def issue(api,gate,root,models,domain,part,out):
    original,meta=source(domain)
    labels=meta["model"]["vocabulary"]
    basis=HERE/f"rerank_{domain}_a.json"
    fits=json.loads(basis.read_bytes())
    check(fits["code"]==digest(HERE/"rerank_fit.py") and fits["plan"]==PLAN and fits["original"]==digest(original),
          "model family")
    check(fits["library"]==api.lock and fits["gate"]==GATE,"assembly")
    reference={}
    trees={}
    for name in FAMILIES:
        path=models/(name+".json")
        head=fits["heads"][name]
        check(digest(path)==head["filename"],"head")
        reader=json.loads(path.read_bytes())
        reference[name]=reader["original"]
        trees[name]=Tree(api,reader["tree"])
        check(pin(trees[name].data)==head["scale"]["code"],"packed model")
    data=root/domain
    phase="b" if part=="dev" else "c"
    docs=HERE/f"mixed_{domain}_{phase}_orders.json"
    orders=json.loads(docs.read_bytes())
    proposals=data/(phase.upper()+".bin")
    text=data/part/"free/items"
    check(orders["features"]==digest(text) and orders["proposals"]==digest(proposals)
          and orders["fit"]==digest(original) and orders["vocabulary"]==labels,"frozen probabilities")
    cost=Counter()
    design=defaultdict(list)
    native=defaultdict(list)
    slots=0
    spans=[]
    with out.open("xb") as io:
        for (i,x),(j,probs,answers,_,_) in zip(rows(text),rows(proposals),strict=True):
            check(i==j,"original order")
            b=tuple(answers["base"])
            options=list(actions(labels,probs,b,x,gate))
            result={"base":b,"prior":answers["safe"],"prior_exact":answers["exact_safe"]}
            cost["prior"]+=4
            cost["prior_exact"]+=5
            if not options:
                check(len(b)>1,"frozen")
                result.update({key:b for key in KEYS})
            else:
                check(options[0][0]==b and len(b)<2,"first keep")
                slots+=1
                for name in FAMILIES:
                    entries=[]
                    for action,g,features in options:
                        if name=="pair" and action==b:
                            entries.append((action,g,None,0))
                            continue
                        value,_=trees[name].evaluate(features)
                        index=len(native[name])
                        design[name].append(features)
                        native[name].append(value)
                        entries.append((action,g,index,value))
                    for g in range(3):
                        key=f"{name}{g}"
                        allowed=[item for item in entries if item[1]<=g]
                        cost[key]+=sum(v[2] is not None for v in allowed)
                        winner=max(allowed,key=lambda k:k[3])
                        result[key]=winner[0]
                        spans.append((name,key,[v[2] for v in allowed],winner[2]))
            io.write(dump([i,result]))
    stats={}
    floats={}
    for name,model in trees.items():
        model.verify()
        scale=fits["heads"][name]["scale"]["factor"]
        floats[name]=list(apply_tree(reference[name],design[name]))
        err=max(float(abs(y-v*scale/(1<<64))) for y,v in zip(floats[name],native[name],strict=True))
        check(err<1e-11,"agreement")
        stats[name]=dict(calls=len(native[name]),maximum=err)
    diff=Counter()
    for family,key,indices,chosen in spans:
        floating=max(indices,key=lambda idx:0 if idx is None else floats[family][idx])
        diff[key]+=int(floating!=chosen)
    return dict(code=digest(Path(__file__)),head=digest(basis),original=digest(docs),issued=digest(out),
                costs=cost,errors=stats,decision_differences=diff,eligible=slots)


def evaluate(domain,part,root,output,record,old):
    doc=HERE/f"mixed_{domain}_{part}.json"
    info=json.loads(doc.read_bytes())
    path=root/domain/part/"judge/items"
    check(info["judge"]==digest(path) and record["issued"]==digest(output),"attached outcome")
    totals=defaultdict(Counter)
    moves=defaultdict(Counter)
    for (i,answers),(j,truth) in zip(rows(output),rows(path),strict=True):
        check(i==j and set(answers)=={"base","prior","prior_exact",*KEYS},"arm coverage")
        y=set(truth)
        base=set(answers["base"])
        previous=set(answers["prior"])
        for name,a in answers.items():
            action=set(a)
            check(len(a)==len(action) and (len(base)<2 or action==base) and "BookRestaurant" not in action-base,
                  "per-example constraints")
            totals[name].update(n=1,correct=int(action==y),multi=int(len(y)>1 and action==y),
                                extra_booking=int("BookRestaurant" in action-y),changed=int(action!=base),
                                fixed=int(y!=base and action==y),lost=int(y==base and action!=y),
                                wins_prior=int(action==y and previous!=y),losses_prior=int(action!=y and previous==y))
        for name in FAMILIES:
            for r in (1,2):
                before=set(answers[name+str(r-1)])
                after=set(answers[name+str(r)])
                moves[name+str(r)].update(changes=int(before!=after),wins=int(before!=y and after==y),
                                          losses=int(before==y and after!=y))
    for arm,method in (("prior","safe"),("prior_exact","exact_safe"),("base","base")):
        check(all(old["summary"][method][k]==v for k,v in totals[arm].items()
                  if k not in ("wins_prior","losses_prior")),"independent score")
    for name in KEYS:
        check(totals[name]["n"]==info["rows"] and totals[name]["correct"]-totals["prior"]["correct"]==
              totals[name]["wins_prior"]-totals[name]["losses_prior"],"accounting")
    return dict(summary=totals,marginal=moves,inputs=record)


def run(api,guard,domain,root,models,out):
    result=dict(source=digest(Path(__file__)),plan=PLAN,exploratory=True,domain=domain)
    out.mkdir(mode=0o700)
    for p,part in [("b","dev"),("c","test")]:
        path=out/p
        orders=issue(api,guard,root,models,domain,part,path)
        doc=HERE/f"mixed_{domain}_{p}.json"
        original=json.loads(doc.read_bytes())
        check(original["ticket"]==orders["original"],"original")
        record=evaluate(domain,part,root,path,orders,original)
        result[p]=record
        if p=="b":
            def key(name):
                return (record["summary"][name]["correct"],int(name=="prior"),-orders["costs"][name])
            result["selected"]=max(("prior",*KEYS),key=key)
    return result


if __name__=="__main__":
    api=Stack(Path(sys.argv[1]))
    fds=[]
    try:
        gate=mapped(Path(sys.argv[2]),GATE,"mixed",fds)["set_wide"]
        result=run(api,gate,sys.argv[3],*map(Path,sys.argv[4:]))
        print(json.dumps(result,sort_keys=True,indent=2))
    finally:
        api.close()
        for fd in fds:
            os.close(fd)
