"""Score fixed failure-to-retry graphs without the problem or patch contents."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import chain
import json
import sys
import numpy as np
from diversity_graph import inspect, HERE, fit, splits, probabilities, require

METHODS = ("learned","global_top","same_degrees","uniform")


def eval_matrix(panel,held):
    y = np.asarray(panel.responses,dtype=np.int64)[:,held,:]
    passed, calls = y[:,:,0],y[:,:,1]
    require(np.isin(passed,[0,1]).all() and (calls>0).all(),"table")
    fail = 1-passed
    return dict(first=passed.sum(1).tolist(),first_calls=calls.sum(1).tolist(),
                rescued=(fail@passed.T).tolist(),extra=(fail@calls.T).tolist(),
                oracle=int(passed.max(0).sum()))


def degrees(phi):
    c = Counter(phi)
    return dict(targets=len(c),largest=max(c.values()),squared=sum(x*x for x in c.values()),
                mutual=sum(int(i==phi[j]) for i,j in enumerate(phi))//2)


def score(b,held,lock):
    v = eval_matrix(b,held)
    phi,glob = (lock[k] for k in METHODS[:2])
    n = len(phi)
    null, ways = probabilities(phi)
    rows = []
    for i in range(n):
        line = dict(attempts=len(held),first=v["first"][i],first_calls=v["first_calls"][i],oracle=v["oracle"])
        for name in ("rescued","extra"):
            a = v[name][i]
            line[name+"_learned"] = a[phi[i]]
            line[name+"_global_top"] = a[glob[i]]
            line[name+"_same_degrees"] = sum(p*u for p,u in zip(null[i],a,strict=True))
            line[name+"_uniform"] = F(sum(a)-a[i],n-1)
        rows.append(line)
    s = aggregate(rows)
    return rows,dict(ways=ways,learned=degrees(phi),global_top=degrees(glob),
                     changed=sum(a!=b for a,b in zip(phi,glob)),summary=s)


def aggregate(rows):
    t = {k:sum(r[k] for r in rows) for k in rows[0]}
    t["retry"] = t["attempts"]-t["first"]
    t["remaining"] = t["oracle"]-t["first"]
    t["advantage"] = t["rescued_learned"]-t["rescued_global_top"]
    t["edge_effect"] = t["rescued_learned"]-t["rescued_same_degrees"]
    t["calls_delta"] = t["extra_learned"]-t["extra_global_top"]
    t["pass"] = (t["advantage"]>0 and t["edge_effect"]>0 and t["calls_delta"]<=0)
    for m in METHODS:
        require(0<=t["rescued_"+m]<=t["remaining"]<=t["retry"] and
                t["extra_"+m]>=t["retry"],"out of bounds")
    return t


def run(panels,locks,splitter=splits):
    out = {}
    seen = defaultdict(set)
    coll = defaultdict(list)
    for key,g,p,train,b,held in splitter(panels):
        lock = locks[key][g]
        require(fit(p,train)==lock,"graph changed")
        require(not set(held).intersection(seen[key]),"test duplicated")
        seen[key].update(held)
        rows,stats = score(b,held,lock)
        out.setdefault(key,dict(clients=list(b.clients),groups={} ))["groups"][g] = stats
        coll[key].append(rows)
    require(out.keys()==locks.keys(),"plan changed")
    for key,v in out.items():
        require(set(v["groups"])==set(locks[key]),"extra group")
        count = len(panels[key.split("_")[-1]].tasks)
        require(seen[key]==set(range(count)),"coverage")
        v["by_client"] = [aggregate(col) for col in zip(*coll[key],strict=True)]
        v["total"] = aggregate(list(chain.from_iterable(coll[key])))
    return out


if __name__=="__main__":
    _,panels = inspect(sys.argv[1])
    locks = json.loads((HERE/"diversity_lock.json").read_bytes())
    results = run(panels,locks)
    for name,data in results.items():
        (HERE/("diversity_"+name+".json")).write_text(
           json.dumps(data,sort_keys=True,separators=(",",":"),default=str)+"\n")
    print(json.dumps({k:v["total"] for k,v in results.items()},sort_keys=True,indent=2,default=str))
