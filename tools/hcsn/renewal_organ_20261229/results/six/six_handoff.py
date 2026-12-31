"""Prepare fixtures from locked recognition only. No semantic truth in the app fixtures."""
import hashlib
import numpy as np
from six_pool import Binder,checked
from six_seal import open_seal
from six_devscore import save
from six_pack import prepare
def select(src):
    checked(src,'json')
    out=[];base=0
    for part in ('hold0','hold1'):
        b=Binder(src,part,False)
        try:
            for mode in ('p','l'):
                ids=[i for i,(_,r)in enumerate(b.rows)if r['COND']==mode]
                def order(i):
                    return (hashlib.sha256(('six-app-v1/%s/%d'%(part,i)).encode('ascii')).digest(),i)
                out.extend(base+i for i in sorted(ids,key=order)[:8])
            base+=len(b.rows)
        finally:b.close()
    if len(set(out))!=32 or base!=2040:raise ValueError('sample')
    return np.asarray(out,dtype='<i4')
def build(jobs,pins,seal,lock,src,d):
    pred=open_seal(jobs,pins,seal,lock)
    full=np.vstack([pred[k]['hdiff4']for k in ('hold0','hold1')])
    ids=select(src)
    assert full.shape==(2040,6)
    a=prepare(full,d/'desktop',seed=321597)
    b=prepare(full[ids],d/'mobile',seed=321597)
    save(d,'fixtures.json',dict(arm='hdiff4',lock=lock,desktop=a,mobile=b,
        mobile_index=hashlib.sha256(ids.tobytes()).hexdigest()))
