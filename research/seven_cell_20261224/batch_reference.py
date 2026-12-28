"""Check the assistant view against immutable upstream functions. Never evaluate archive content."""
import ast
from collections import Counter
from fractions import Fraction
import importlib.util
import json
import sys
from pathlib import Path

from batch_fit import COPY,fit
from batch_view import DOMAINS,TEACHERS,panel
from room_data import check,digest,encode
from site_data import HERE,read

PINS={"prefix.py":"e4e149a621ff11e6607d714f4b368c432955c030801713d0fcd4f3c646a471e4",
      "transfer_domain/visibility.py":"8b285a2ed9fc49c026c25939204c87eed6578ca6d3e19ac15b170101daf1d1b6",
      "inputs.json":"5fd70c6ed3758e7d7cbb5a9f705aab9a25dff802ffe643cab8404cb795c323fd"}


def reference(path):
    for file,pin in PINS.items():
        check(digest((path/file).read_bytes())==pin,"fixed source")
    spec=importlib.util.spec_from_file_location("batch_prior",path/"prefix.py")
    prior=importlib.util.module_from_spec(spec)
    sys.modules["batch_prior"]=prior
    spec.loader.exec_module(prior)
    tree=ast.parse((path/"transfer_domain"/"visibility.py").read_bytes())
    tree.body=[f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name in ("keep","agent_view","check")]
    check(len(tree.body)==3,"visibility functions")
    scope={}
    exec(compile(tree,"visibility.py","exec"),scope)
    return prior,scope["agent_view"]


def compare(ref,folder,d,train):
    base,project=ref
    domain=DOMAINS[d]
    rows,_=panel(folder,d,train)
    cursor=iter(rows)
    for source in TEACHERS:
        ids,episodes=base.read(folder,domain,source)
        selected=set(base.split(ids)[0 if train else 1])
        for ep in project(episodes):
            task=base.task_root(domain,ep["task_id"])
            if task not in selected or (train and ep["reward_info"]["reward"]!=1):
                continue
            entries=iter(base.project(domain,source,ep))
            old=(0,)*64
            prior=0
            for i,m in enumerate(ep["messages"]):
                if m["role"]!="assistant":
                    continue
                q=tuple(base.ACTIONS[domain].index(u["name"]) for u in (m.get("tool_calls") or []))
                if i and ep["messages"][i-1]["role"] in ("user","tool"):
                    record=next(cursor)
                    original=next(entries)
                    prev=ep["messages"][i-1]
                    n=0
                    if prev["role"]=="tool":
                        try:
                            x=prev.get("content")
                            if isinstance(x,str):
                                x=json.loads(x)
                            obj=x.get(("reservations","orders")[d]) if isinstance(x,dict) else None
                            if isinstance(obj,list):
                                n=min(len(obj),13)
                        except ValueError:
                            pass
                    z=tuple(int(j==n) for j in range(14))
                    check(record.x==(1,)+original.x+old+z+(prior,)+tuple(i*prior for i in z) and
                          (task,ep["trial"],source,q,n,prior)==
                          (record.task,record.trial,record.source,record.y,record.n,record.prior) and
                          (q[0] if q else 0)==original.y,"exact visible steps")
                    old=original.x
                prior=int(prior or len(q)>1)
            check(next(entries,None) is None,"all labels")
    check(next(cursor,None) is None,"all prefixes")
    return rows


def check_scores(rows,net,d,target):
    names,w=net["copy"]
    w=w.tolist()
    evidence=[]
    hit=Counter()
    by_task={}
    for r in rows:
        allowed=2<=r.n<=12
        scores=[sum(v for b,v in zip(r.x,col,strict=True) if b) for col in zip(*w,strict=True)]
        values=[(v,j) for j,v in enumerate(scores) if allowed or names[j]!=COPY]
        values.sort(reverse=True)
        choice=names[values[0][1]] if values[0][0]>values[1][0] else None
        if choice==COPY:
            choice=(5+d,)*r.n
        match=choice==r.y
        by_task.setdefault(r.task,[]).append(int(match))
        if choice and len(choice)>1:
            hit["complete"]+=int(match)
            hit["false"]+=int(len(r.y)<2)
        if allowed:
            # This separate diagnostic always uses a single or reply fallback.
            delta=scores[-1]-max(s for s,name in zip(scores,names,strict=True) if name!=COPY and len(name)<=1)
            evidence.append((delta,len(r.y)<2,r.y==(5+d,)*r.n))
    macro=sum(Fraction(sum(vals),len(vals)) for vals in by_task.values())/len(by_task)
    check([macro.numerator,macro.denominator]==target["macro_fraction"] and
          all(hit[k]==target[k] for k in ("complete","false")) and
          sum(sum(v) for v in by_task.values())==target["correct"],"Python integer reconstruction")
    ceiling=max(x for x,negative,_ in evidence if negative)
    return dict(eligible=len(evidence),matching=sum(p for _,_,p in evidence),
                zero_false_max=sum(p and x>ceiling for x,_,p in evidence),
                full_macro=float(macro),null_max_q20=ceiling,
                positive_max_q20=max(x for x,_,p in evidence if p))


def run(folder,src):
    ref=reference(src)
    archive=read(HERE/"batch_scores.json")
    nets,manifest=fit(folder)
    check(digest(encode(manifest))==archive["lock"],"locked fit")
    out={}
    for d,name in enumerate(DOMAINS):
        n=len(compare(ref,folder,d,True))
        held=compare(ref,folder,d,False)
        metrics=archive["domains"][name]["pooled"]
        result=check_scores(held,nets[name],d,metrics["copy"])
        check(result["matching"]==metrics["list"]["complete"],"copy opportunity")
        out[name]=dict(train=n,test=len(held),threshold=result)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
