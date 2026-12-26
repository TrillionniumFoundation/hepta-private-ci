"""An alternate dense CPU check, with direct subtraction of held-file sums."""
from pathlib import Path
import json
import sys
import numpy as np
from sense_prepare import check,digest,pin,HERE


def compute(path):
    reference=json.loads((HERE/"dialogue_weights.json").read_bytes())["result"]
    check(digest(path)==reference["data"],"same sufficient statistics")
    pairs=np.fromfile(path,dtype="<i4").astype(np.int64).reshape(31,48,8,2)
    train=pairs.sum(0,keepdims=True)-pairs
    base=train.sum(2,keepdims=True)
    global_sum=train.sum((1,2),keepdims=True)
    pool=np.where(base[:,:,:,0:1]>0,base,global_sum)
    a=(train[:,:,:,1]*pool[:,:,:,0]).ravel()
    b=np.broadcast_to(pool[:,:,:,1],train.shape[:-1]).ravel()
    q,d=pairs.reshape(-1,2).T
    kept=q!=0
    a,b,q,d=(t[kept] for t in (a,b,q,d))
    totals=[]
    orders=[]
    for start in range(0,65536,128):
        volume=np.arange(start,start+128,dtype=np.int64)
        buy=(a+volume[:,None]*b>0).astype(np.int64)
        totals.append(buy@d)
        orders.append(buy@q)
    totals=np.concatenate(totals).astype("<i8")
    orders=np.concatenate(orders).astype("<i8")
    check(pin(totals.tobytes())==reference["totals"] and pin(orders.tobytes())==reference["orders"],"paths")
    return dict(weights=65536,positions=65536*len(a),claims_matched=True,source=digest(Path(__file__)),
                totals=reference["totals"],orders=reference["orders"])


if __name__=="__main__":
    print(json.dumps(compute(Path(sys.argv[1])),sort_keys=True,indent=2))
