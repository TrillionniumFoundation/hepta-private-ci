"""Fixed first-panel selection. No second-panel label scoring here."""
import json
from pathlib import Path
import sys
import numpy as np
from .mass_direct import best
from .mass_inputs import D,admit,code,data,need
from .mass_menu import inputs,features,readout
from .mass_menu_score import EXTERNAL
from .mass_score import decision,HERE


def table(root):
    _,truth,lang,_,flags,_ = data(root,True)
    x,p,full,label,*_ = inputs(root)
    a,_ = features(root,"e")
    b,_ = features(root,"v")
    tests = [a[D:],b[:2200]]
    pred = [None]
    for mask in range(1,16):
        j,y = admit(truth,lang,flags,mask)
        if mask==15:
            need(np.array_equal(j,full) and np.array_equal(y,label),"support")
        w = readout(x[j],y,p,"shift",64,2)
        pred.append([best(t@w) for t in tests])
    baseline = json.loads((HERE/"mass_menu_score.json").read_bytes())
    need(decision(pred[15][0])==baseline["panels"]["one"]["shift"]["actions"],"first")
    need(decision(pred[15][1])==EXTERNAL["shift"],"second")
    first = [None]+[(row[0]==truth[D:]).reshape(-1,10)[:,4:].sum(0).tolist()
                    for row in pred[1:]]
    return pred,first


def solve(v):
    n = len(v)-1
    need(n in (1,3,7,15),"masks")
    parents = [[]]+[[i^bit for bit in (1,2,4,8) if i&bit and i!=bit]
                     for i in range(1,n+1)]
    opts = [[]]+[[j for j in range(1,i+1) if j&i==j] for i in range(1,n)]+[[n]]
    total = [0]+[sum(r) for r in v[1:]]
    loss = [[0]*(n+1)]+[[0]+[max(a-b for a,b in zip(x,y,strict=True))
                                  for y in v[1:]] for x in v[1:]]
    def search(cap,first):
        f = [0]*(n+1)
        count = 0
        best_key = None
        def walk(i,score,short):
            nonlocal count,best_key
            if i>n:
                count += 1
                key = (-score,short,tuple(f))
                if best_key is None or key<best_key:
                    best_key = key
                return first
            for a in opts[i]:
                if any(loss[f[j]][a]>cap for j in parents[i]):
                    continue
                f[i] = a
                if walk(i+1,score+total[a],max(short,total[i]-total[a])):
                    return True
            return False
        walk(1,0,0)
        if count:
            neg,r,k = best_key
            return dict(total=-neg,shortfall=r,f=list(k),count=count,limit=cap)
    allowed = sorted({0}|{c for row in loss for c in row if c>0})
    lo,hi = -1,len(allowed)-1
    while hi>lo+1:
        mid = (lo+hi)//2
        if search(allowed[mid],True):
            hi = mid
        else:
            lo = mid
    ans = search(allowed[hi],False)
    return dict(strict=ans if hi==0 else None,least=ans)


def choose(root):
    p,v = table(root)
    old = json.loads((HERE/"mass_stats.json").read_bytes())["subsets"]
    original = [None]+[old[str(i)]["language"] for i in range(1,16)]
    published = json.loads((HERE/"mass_rollout.json").read_bytes())["free"]
    prior = solve(original)["strict"]
    need(prior["count"]==published["count"] and
         all(prior[k]==a for k,a in published["maximum"].items()),"transfer control")
    return dict(training=v,actions=[[decision(x) for x in pair] for pair in p[1:]],
                control=prior["f"],result=solve(v))


if __name__=="__main__":
    print(code(choose(sys.argv[1])))
