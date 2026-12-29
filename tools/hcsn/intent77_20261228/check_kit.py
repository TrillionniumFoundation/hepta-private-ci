"""Re-derive the offline decisions with only the selected physical rows."""
import json
from pathlib import Path
import numpy as np
from .infer import Early
from .field import dig,require,SIZES
from .evaluate import acquire


def audit(root,data,grid):
    names,queries,gold=acquire(data)
    results={}
    for size in SIZES:
        model=Early(root,size)
        rows=list(model.classify(queries))
        pred=np.array([names.index(r['top'][0]) for r in rows],'<i8')
        deferred=sum(r['status']=='review' for r in rows)
        require(dig(pred)==grid[size]['output'] and deferred==grid[size]['deferred'],'offline replay')
        results[size]=dict(output=dig(pred),n=len(rows),correct=int((pred==gold).sum()),deferred=deferred)
    return results


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    for k in ('root','data','grid'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    print(json.dumps(audit(a.root,a.data,json.loads(a.grid.read_bytes())),indent=2))
