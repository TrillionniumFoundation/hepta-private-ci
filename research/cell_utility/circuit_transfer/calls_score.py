"""Finite transfer against a fixed, per-source usage histogram control."""
from collections import defaultdict,Counter
from fractions import Fraction as F
import json
import sys
import numpy as np

from calls_fit import validate,split,train,digest,require,CUTS,PAY,HERE

LEVELS = ("source","bin","calls","task")


def upper(y,c,keys,i):
    # All rows are failed first attempts by the same source i.
    scores = PAY*y-c
    n = len(scores)
    require(y.shape==c.shape and len(keys)==n and np.all(y[:,i]==0),"visibility")
    if n==0:
        return 0,[],0
    labels,inv = np.unique(keys,return_inverse=True)
    rows = np.zeros((len(labels),scores.shape[1]),dtype=np.int64)
    np.add.at(rows,inv,scores)
    change = np.column_stack((np.zeros(len(labels),dtype=np.int64),rows)).argmax(1)-1
    require(not np.any(change==i),"self retry")
    s = int(np.maximum(0,rows.max(1)).sum())
    staged = [(int(k),int(j)) for k,j in zip(labels,change)]
    achieved = sum(int(scores[r,change[inv[r]]]) for r in range(n) if change[inv[r]]>=0)
    require(s==achieved,"upper endpoint unattained")
    return s,staged,len(labels)


def measure(y,c,choice,i):
    rows = np.flatnonzero(choice>=0)
    j = choice[rows]
    require(len(choice)==len(y) and np.all(choice>=-1) and not np.any(j==i)
            and np.all(j<y.shape[1]),"illegal offer")
    wins = int(y[rows,j].sum())
    calls = int(c[rows,j].sum())
    return [PAY*wins-calls,len(rows),wins,calls]


def null(y,c,choice):
    # Index -1 is always stopped and contributes zero.
    if not len(y):
        return [F(0),0,F(0),F(0)]
    f = Counter(int(v) for v in choice if v>=0)
    def count(m):
        return F(sum(int(m[:,j].sum())*freq for j,freq in f.items()),len(y))
    wins,calls = count(y),count(c)
    return [PAY*wins-calls,sum(f.values()),wins,calls]


def add(rows):
    return [sum(v) for v in zip(*rows,strict=True)]


def one(x,i,table):
    a = x[x[:,i,0]==0]
    n = len(a)
    y,c = a[:,:,0],a[:,:,1]
    exact = c[:,i]
    bins = np.searchsorted(CUTS,exact,side="right")
    levels = (np.zeros(n,dtype=int),bins,exact,np.arange(n))
    cap,actions,nodes = zip(*(upper(y,c,k,i) for k in levels))
    require(all(j<=k for j,k in zip(cap,cap[1:])),"upper monotonicity")
    scores,chosen = {},{}
    for method,g in table.items():
        chosen[method] = np.asarray(g[i],dtype=int)[bins]
        scores[method] = measure(y,c,chosen[method],i)
        require(scores[method][0]<=cap[1],"failed class bound")
    scores["null"] = null(y,c,chosen["shrink"])
    require(scores["null"][0]<=cap[0],"null class bound")
    require(scores["static"][0]<=cap[0],"constant class bound")
    same = chosen["static"]
    new = chosen["shrink"]
    changes = [int(np.sum(q)) for q in ((same<0)&(new>=0),(same>=0)&(new<0),
                                      (same>=0)&(new>=0)&(new!=same))]
    return dict(scores=scores,failed=n,cap=list(cap),classes=list(nodes),changes=changes),actions


def group(rows):
    scores = {k:add([v["scores"][k] for v in rows]) for k in rows[0]["scores"]}
    s = scores["shrink"][0]
    return dict(scores=scores,failed=sum(t["failed"] for t in rows),
                cap=add([v["cap"] for v in rows]),classes=add([v["classes"] for v in rows]),
                changes=add([v["changes"] for v in rows]),
                higher=all(s>v[0] for k,v in scores.items() if k!="shrink"))


def evaluate(panels,locks):
    out = {}
    by = defaultdict(list)
    for key,g,p,idx,b,held in split(panels):
        table = locks[key][g]
        require(train(p,idx)==table,"precomputed graph mismatch")
        x = np.array(b.responses,dtype=np.int64)[:,held,:].transpose(1,0,2)
        pairs = [one(x,i,table["table"]) for i in range(len(b.clients))]
        data,policy = zip(*pairs)
        by[key].append(data)
        out.setdefault(key,dict(clients=list(b.clients),projects={} ))["projects"][g] = dict(
            **group(data),policy_sha256=digest(policy),test_sha256=digest(x.tolist()))
    for k,rows in by.items():
        totals = group([r for g in rows for r in g])
        clients = [group(col) for col in zip(*rows,strict=True)]
        diff = [v["scores"]["shrink"][0]-v["scores"]["static"][0] for v in clients]
        totals["net_vs_static"] = diff
        totals["qualified"] = totals["higher"] and min(diff)>=0
        out[k].update(total=totals,per_source=clients)
    return out


def main(root):
    _,panels = validate(root)
    lock = json.loads((HERE/"calls_lock.json").read_bytes())
    out = evaluate(panels,lock)
    for name,data in out.items():
        (HERE/("calls_"+name+".json")).write_text(json.dumps(data,separators=(",",":"),
                                           default=str,sort_keys=True)+"\n")
    print(json.dumps({k:v["total"] for k,v in out.items()},indent=2,default=str,sort_keys=True))


if __name__=="__main__":
    main(sys.argv[1])
