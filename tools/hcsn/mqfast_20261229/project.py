"""Expand the indexed residual, seven heads and terminal states in scale.py order."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter as now
import numpy as np

from ..multihop_20261229.facts import PINS,USED,check,questions,records
from .extract import SIZES,reference,peak
from .sparse import Kernel,get_cache,decode
from .exercise import path_sha


def states(kernel,hits,count,batch=256):
    """Yield layer and query offset followed by [boundary / ready, batch, width]."""
    for j,g,n,*_ in kernel.layers:
        lo,hi=kernel.locations[j]
        positions,indices=hits[g]
        keep=(indices>=lo)&(indices<hi)
        which=positions[keep]
        cols=indices[keep]-lo
        for a in range(0,count,batch):
            b=min(a+batch,count)
            sub=(which>=a)&(which<b)
            part=np.broadcast_to(kernel.state[:,0,None,None],(2,b-a,kernel.d)).copy()
            part[:,which[sub]-a,cols[sub]]=kernel.state[:,1,None]
            yield j,a,part


def forward(kernel,queries,heads,bias):
    h,order=kernel.run(queries,trace=True)
    expanded=np.pad(h,((0,0),(0,kernel.d-USED)))
    readouts=[expanded@w.T+b for w,b in zip(heads,bias,strict=True)]
    return expanded,readouts,states(kernel,order,len(queries))


def verify(cache,source,evidence):
    report={}
    for key in PINS:
        q=questions(records(source,key))
        for size in SIZES:
            legacy=reference(evidence,size,key)
            info,x,heads,bias=get_cache(cache/f'{size}_{key}.npz')
            kernel=Kernel(info,x)
            start=now()
            h,readouts,parts=forward(kernel,q,heads,bias)
            hs,hd,st=sha256(),sha256(),sha256()
            hs.update(h.data)
            for y in readouts:
                hd.update(y.data)
            n=0
            for j,i,part in parts:
                st.update(part.data)
                n+=part.nbytes
            paths=decode(h[:,:USED],q)
            seconds=now()-start
            check(n==8*len(q)*kernel.d*kernel.l and path_sha(paths)==legacy['digest'],'output')
            digests=dict(hidden=hs.hexdigest(),heads=hd.hexdigest(),state=st.hexdigest())
            check(all(legacy['metrics'][field]==digest for field,digest in digests.items()),
                  'stage expansion')
            report[f'{size}_{key}']=dict(**digests,seconds=seconds,state_bytes=n,
                                          hidden_bytes=h.nbytes,heads_bytes=sum(m.nbytes for m in readouts),
                                          peak_kib=peak(),path_digest=path_sha(paths))
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('cache','source','evidence'):
        p.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(p.parse_args())),indent=2,sort_keys=True))
