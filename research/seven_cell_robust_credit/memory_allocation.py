"""Post hoc 48-tree allocation on disclosed C. No further B evaluations."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from london_check import leaves
from meter_source import HERE,check
from retention_check import FIXED,columns,raw_table
from weekly_rank import priority
from weekly_verify import prices


def variants(v):
    check(v.shape[:2]==(6,48),"trees")
    ids = np.arange(48)
    for i,key in enumerate(FIXED):
        yield key,v[i].mean(axis=0)
    # Six rotations average back to the full forest predictor before rounding.
    for prefix,pattern in (("cycle",ids%6),("block",ids//8)):
        group = [v[(pattern+i)%6,ids].mean(axis=0) for i in range(6)]
        check(np.allclose(np.mean(group,axis=0),np.mean(v,axis=(0,1)),atol=1e-14,rtol=0),"cover")
        for i,est in enumerate(group):
            yield prefix+str(i),est
    for i in range(6):
        yield "spoke"+str(i),v[:,i*8:(i+1)*8].mean(axis=(0,1))
    yield "full",v.mean(axis=(0,1))


def policy(values,parent,p,err):
    score = np.rint(values.reshape(-1,28)*10**6).astype(np.int64)
    q = parent.sum(axis=1,keepdims=True)
    actions = priority(score,parent)>=28-q
    check(np.all(actions.sum(axis=1,keepdims=True)==q),"weekly budget")
    charge = np.where(actions,p,err).sum(axis=1,keepdims=True)
    norm = 28*p+err.sum(axis=1,keepdims=True)
    loss = charge*10**6//norm
    hits = actions==(err>p)
    return [int(loss.sum()),int(hits.sum()),int(actions.sum())]


def group(c,terms,root,g,training,ref):
    subjects = list(range(g+1,371,10))
    part = []
    masks,errors,prices = [],[],[]
    for j in subjects:
        p,h = terms[j]
        for i in range(0,140,28):
            x = c[j][i:i+28]
            y = c[j][i+28:i+56]
            part.append(columns(x,c[j][:i],p))
            masks.append([int(v>h) for v in x])
            errors.append([abs(t-u) for t,u in zip(x,y,strict=True)])
            prices.append(p)
    forest = []
    for name in FIXED:
        design = np.vstack([row[name] for row in part])
        forest.append(leaves(name,design,root,g,training["files"][name]))
    trees = np.stack(forest)
    totals = {}
    for k,values in variants(trees):
        totals[k] = policy(values,np.asarray(masks),np.asarray(prices)[:,None],np.asarray(errors))
        if k in FIXED:
            check(totals[k]==[ref[k][field] for field in ("loss","hits","reads")],"prior")
    for name in ("H","G","inherited"):
        totals[name] = [ref[name][field] for field in ("loss","hits","reads")]
    return totals


def run(folder,root,w):
    check(w in range(3),"disclosed only")
    c = raw_table(folder,w,"C",168)
    terms = prices(raw_table(folder,w,"A",140))
    raw = (HERE/f"retention_fit{w}.json").read_bytes()
    book = json.loads(raw)
    result = json.loads((HERE/f"retention_results{w}.json").read_bytes())
    check(result["training"]==sha256(raw).hexdigest(),"pin")
    rows = [group(c,terms,root,g,entry,ref) for g,(entry,ref) in enumerate(
        zip(book["training"],result["groups"],strict=True))]
    return dict(wave=w,results=rows)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3])),
                     sort_keys=True,separators=(",",":")))
