"""Score a fresh utterance from the two installed row subsets. Never dispatch an action."""
import argparse
from pathlib import Path
import json
import numpy as np
from .field import WIDTH,FIRST,SIZES,features,require,fetch,paired,decide
from .evaluate import CAT,GAP
from .grid import snap
from .write import open_patch
from ..device_readout_20261228.emit import basis,dig
from ..standalone_20261228.hcsn import normalize


class Early:
    def __init__(self,root,size):
        names=json.loads(fetch(root/'categories.json',CAT))
        require(len(names)==77,'category count')
        self.names=names
        self.size=size
        self.d=SIZES[size][0]
        parent=json.loads((root/'installed.json').read_bytes())[size]
        self.patch=open_patch(root/'patch',size,parent)
        self.features=basis(self.d)[:,FIRST:FIRST+WIDTH].copy()
        self.bias=np.float32(np.log((.91-.05)/(1.-.91))-4)

    def read(self,queries):
        require(0<len(queries)<=4096 and all(isinstance(q,str) and len(q)<=20000 for q in queries),'batch')
        x=features(queries)
        z=normalize(((self.d/WIDTH)**.5*x@self.features.T).astype('<f4'))
        drive=(z@self.patch['drive'].T).reshape(-1,77,2)
        time=(z@self.patch['time'].T+self.bias).reshape(-1,77,2)
        return snap(drive,time)

    def classify(self,queries):
        for start in range(0,len(queries),128):
            a,b=self.read(queries[start:start+128])
            val=paired(a,b)
            order,gap=decide(val)
            for j,idx in enumerate(order):
                status='review' if gap[j]<=GAP or val[j,idx[0]]<=GAP else 'candidate'
                yield dict(size=self.size,status=status,top=[self.names[int(k)] for k in idx[:3]],
                           margin=float(gap[j]),scores=[float(val[j,k]) for k in idx[:3]])


def main():
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=SIZES)
    p.add_argument('requests',nargs='+')
    p.add_argument('--root',type=Path,default=Path.cwd())
    a=p.parse_args()
    for row in Early(a.root,a.size).classify(a.requests):
        print(json.dumps(row,allow_nan=False))


if __name__=='__main__':
    main()
