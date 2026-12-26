"""Fit integer fallback tables from complete published histories on the training side."""
import json
import sys
import numpy as np
from verified_graph import validate,split,HERE,require
from diversity_graph import fit
from diversity_data import digest

CUTS = (16,32,64,128)
BINS = range(5)
PAY = 200
PRIOR = 32


def order(x,ids,i):
    candidates = [j for j in range(len(ids)) if j!=i and x[j]>0]
    return int(min(candidates,key=lambda j:(-int(x[j]),ids[j]))) if candidates else -1


def observations(panel,idx):
    data = np.array(panel.responses,dtype=np.int64)[:,idx,:]
    solved,calls = data[:,:,0],data[:,:,1]
    group = np.searchsorted(CUTS,calls,side="right")
    score = PAY*solved-calls
    failed = (solved==0)
    items = np.stack([failed & (group==k) for k in BINS],axis=1).astype(np.int64)
    count = items.sum(2)
    sums = items @ score.T
    require(np.array_equal(count.sum(1),failed.sum(1)) and np.array_equal(sums.sum(1),
            failed.astype(np.int64)@score.T),"training counts")
    return count,sums


def train(panel,idx):
    counts,values = observations(panel,idx)
    ids = panel.clients
    n = len(ids)
    old = fit(panel,idx)
    table = dict(stop=[[-1]*5 for _ in ids],popular=[[j]*5 for j in old["global_top"]],
                 recovery=[[j]*5 for j in old["learned"]],static=[],bucket=[],shrink=[])
    for i in range(n):
        f = int(counts[i].sum())
        z = values[i].sum(0)
        table["static"].append([order(z,ids,i)]*5)
        table["bucket"].append([order(row,ids,i) for row in values[i]])
        table["shrink"].append([order(row*f+PRIOR*z,ids,i) for row in values[i]])
    return dict(training=digest([list(ids),counts.tolist(),values.tolist()]), table=table)


def freeze(panels):
    out = {}
    for key,g,p,idx,_,_ in split(panels):
        out.setdefault(key,{})[g] = train(p,idx)
    return out


if __name__=="__main__":
    checks,panels = validate(sys.argv[1])
    print(json.dumps(freeze(panels),sort_keys=True,separators=(",",":")))
