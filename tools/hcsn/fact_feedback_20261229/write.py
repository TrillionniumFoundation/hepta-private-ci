"""Append new first-miss keys in-place. The inverse is checked before any restore."""
from hashlib import sha256
import math
import numpy as np
from ..multihop_20261229.facts import codes,check,CAPACITY,D,HOPS,PAGES,START,USED
from ..multihop_20261229.physical import block,GAIN,destination


def existing(m):
    """Bind the occupied key, bias and complete outgoing column of every old slot."""
    h=sha256()
    for i in range(PAGES*HOPS):
        n=max(0,min(D,m.output_columns-(i%PAGES)*D))
        for name in ('drive.weight','drive.bias','out.weight'):
            x=m.tensors[block(i,name)]
            h.update(np.ascontiguousarray(x[:,:n] if name=='out.weight' else x[:n]).data)
    return h.hexdigest()


def append(m,pairs,writer):
    base=m.output_columns
    count=len(pairs)
    check(base+count<=CAPACITY and list(pairs)==sorted(pairs),'capacity or order')
    if not pairs:return (base,[],[]),dict(assignments=0,field_writes=0,changed=0,key_changes=0)
    keys=list(pairs.keys())
    loc=np.arange(base,base+count)
    tag=codes([q for q,p in keys],32)
    rel=codes([p for q,p in keys],16)
    staged=[]
    for page in sorted(set((loc//D).tolist())):
        there=loc//D==page
        rows=loc[there]%D
        for g in range(HOPS):
            i=g*PAGES+page
            W=m.tensors[block(i,'drive.weight')]
            b=m.tensors[block(i,'drive.bias')]
            Y=m.tensors[block(i,'out.weight')]
            check(np.all(W[rows,:USED]==0) and np.all(b[rows]==-GAIN)
                  and np.all(Y[:,rows]==0),'occupied slot')
            norm=math.sqrt((512+64+32*(g+1))/D+1e-6)
            factor=np.float32(GAIN*norm)
            for offset,width,values in [(START+g*32,32,tag),(1+g*16,16,rel)]:
                view=W[:,offset:offset+width]
                staged.append((view,rows,view[rows].copy(),factor*values[there]))
            staged.append((b,rows,b[rows].copy(),np.full(len(rows),-47*GAIN,dtype='<f4')))
    m.output_columns+=count
    try:
        log,metrics=m.overwrite(list(loc),list(pairs.values()),writer)
    except Exception:
        m.output_columns=base
        raise
    for arr,rows,old,new in staged:
        arr[rows]=new
    metrics['key_changes']=sum(new.size for _,_,_,new in staged)
    return (base,staged,log),metrics


def restore(m,trace):
    base,staged,log=trace
    check(m.output_columns==base+sum(len(cols) for i,cols,a,b in log)//HOPS,'generation')
    for arr,rows,old,new in staged:
        check(arr[rows].tobytes()==new.tobytes(),'stale key')
    m.undo(log)
    for arr,rows,old,new in reversed(staged):
        arr[rows]=old
    m.output_columns=base
