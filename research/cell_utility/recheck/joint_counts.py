"""Direct triangular subtraction and a parity check for the whole-trial panels."""
from collections import Counter
from itertools import combinations
from fractions import Fraction as F
import json
from pathlib import Path
import sys
from .hedge import PINS,load,grade,need


def terminal(t):
    return tuple(i for i in t if i*2 not in t and i*2+1 not in t)


def terms(score):
    # Subtract every previous basis function that is 1 on this tree.
    known={}
    for t in sorted(score,key=lambda t:(len(t),t)):
        z=score[t]-sum(v for key,v in known.items() if set(key)<=set(t))
        if z:
            key=terminal(t)
            need(key not in known)
            known[key]=z
    return known


def order(keys):
    return dict(sorted(Counter(map(len,filter(bool,keys))).items()))


def witness(table,key):
    expanded=set()
    for n in key:
        while n:
            expanded.add(n)
            n//=2
    x=tuple(sorted(expanded))
    need(terminal(x)==key and x in table and key)
    parity=[[],[]]
    for d in range(len(key)+1):
        for remove in combinations(key,d):
            t=tuple(sorted(expanded-set(remove)))
            parity[d%2].append(t)
    def totals(s):
        return Counter(terminal(v) for v in table if set(terminal(v))<=set(s))
    a,b=[sum((totals(t) for t in q),Counter()) for q in parity]
    need({j for j in set(a)|set(b) if a[j]!=b[j]}=={key})
    need(a[key]-b[key]==1)
    values=[F(sum(table[t] for t in q),len(q)) for q in parity]
    return dict(group=key,expanded=x,each=len(parity[0]),scores=list(map(str,values)))


def fit(panel):
    board=grade(panel)
    scores={k:sum(x) for k,(x,q) in board.items()}
    price=terms({k:sum(q) for k,(x,q) in board.items()})
    need(all(len(t)<=1 for t in price))
    total=terms(scores)
    parts=[terms({k:x[j] for k,(x,q) in board.items()}) for j in range(len(panel["summary"]))]
    used=set().union(*parts)
    need(all(sum(c.get(k,0) for c in parts)==total.get(k,0) for k in used|total.keys()))
    masks=Counter()
    union=set()
    for row in panel["summary"]:
        for m,n in row["items"]:
            table={}
            for t in board:
                def wrong(i):
                    if i not in t:
                        return m>>i&1
                    return wrong(2*i) or wrong(2*i+1)
                table[t]=1-wrong(1)
            v=terms(table)
            masks[max(map(len,v),default=0)]+=n
            union.update(v)
    need(used<=union)
    ans=dict(trees=len(board),dimensions=order(map(terminal,board)),aggregate=order(total),
             all_sources=order(used),individual=order(union),by_order=dict(sorted(masks.items())),
             coefficients=[[list(k),total.get(k,0),*[c.get(k,0) for c in parts]] for k in sorted(used)],
             widest=witness(scores,max(total,key=lambda t:(len(t),abs(total[t]),t))))
    return ans,used,union,scores,total


def pair(a,b):
    dev,dkeys,dtrials,base,_=fit(a)
    test,tkeys,ttrials,scores,cost=fit(b)
    need(scores.keys()==base.keys())
    missing=set(cost)-dtrials-{()}
    w=None
    if missing:
        mark=max(missing,key=lambda t:(abs(cost[t])/F(2**len(t)),t))
        w=witness(scores,mark)
        w["dev_scores"]=witness(base,mark)["scores"]
        need(len(set(w["dev_scores"]))==1 and len(set(w["scores"]))==2)
    return dict(development=dev,test=test,additional_for_sources=order(tkeys-dkeys),
                additional_for_trials=order(ttrials-dtrials),missing_totals=sorted(missing),
                blind_spot=w)


def run(folder):
    return {name:pair(*(load(folder,oid) for oid in ids)) for name,ids in PINS.items()}


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
