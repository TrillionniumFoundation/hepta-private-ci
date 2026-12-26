"""Post-hoc development of two set-value heads on A, with the original sparse readouts frozen."""
from collections import Counter
import json
from pathlib import Path
import sys

from dialogue_credit import fit_tree,apply_tree
from trace_fit import readout
from trace_text import ONE,training,predict
from trace_state import pack_tree
from trace_source import HERE,check,digest,dump,put
from trace_route import PRIOR

PLAN="7da5979bde620f6f2afbcc2735a5fa5b22d577b31311a36538f11b828c4b4c09"


def proposals(labels,age,text,paid,guess,probs):
    rank=sorted(range(len(labels)),key=lambda j:(-probs[j],j))
    first,second=rank[:2]
    ordered=[labels[i] for i in rank]
    options={tuple(sorted(ordered[:k])) for k in range(5)}|{tuple(guess)}
    for action in sorted(options,key=lambda choice:(len(choice),choice)):
        k=len(action)
        inside=min((p for y,p in zip(labels,probs,strict=True) if y in action),default=ONE)
        outside=max((p for y,p in zip(labels,probs,strict=True) if y not in action),default=0)
        row=[k,len(guess),inside,outside,probs[first],probs[second],first,second,
             probs[rank[2]],sum(probs),age,paid,len(text),text.count("?"),int(" and " in text.lower())]
        yield action,row


def fit(root,models,dest):
    check(digest(HERE/"COUNT_PLAN.md")==PLAN and digest(HERE/"trace_a.json")==PRIOR,"original protocol")
    ref=json.loads((HERE/"trace_a.json").read_bytes())
    for k,v in ref["inputs"].items():
        check(digest(HERE/k)==v,"training dependencies")
    info=readout()
    x,past,y=training(root,"A")
    features=[]
    paired=[]
    delta=[]
    correct=[]
    stats=Counter()
    for paid in (0,1):
        selected=[i for i,row in enumerate(x) if not paid or row[3]]
        sample=[x[i] for i in selected]
        histories=[past[i] if paid else [] for i in selected]
        raw,scores=predict(models,info,"paid" if paid else "free",sample,histories)
        for i,base,v in zip(selected,raw,scores,strict=True):
            stats["instances"]+=1
            _,_,_,age,_,text=x[i]
            goal=tuple(y[i])
            keep=tuple(base)
            stats["baseline"]+=int(keep==goal)
            for ans,row in proposals(info["vocabulary"],age,text,paid,base,v):
                features.append(row)
                correct.append(int(ans==goal))
                if ans!=keep:
                    paired.append(row)
                    delta.append(int(ans==goal)-int(keep==goal))
    check(len(features)-len(paired)==stats["instances"],"one unchanged choice")
    dest.mkdir(mode=0o700)
    results={}
    for tag,rows,targets in (("pair",paired,delta),("exact",features,correct)):
        tree=fit_tree(rows,targets)
        orig=apply_tree(tree,rows)
        changes=pack_tree(tree)
        fitted=apply_tree(tree,rows)
        path=dest/(tag+".json")
        put(path,dump(tree))
        results[tag]=dict(rows=len(rows),train=dict(Counter(targets)),file=digest(path),pack=changes,
                          zero_sign_differences=int(((orig>0)!=(fitted>0)).sum()))
    return dict(plan=PLAN,prior=PRIOR,instances=dict(stats),families=results,code=digest(Path(__file__)),
                development_only=True,additional_independent_confirmation=False)


if __name__=="__main__":
    print(json.dumps(fit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
