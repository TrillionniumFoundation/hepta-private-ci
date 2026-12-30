"""Compose a learned lifetime predictor with the earlier optical field."""
import json,sys
from pathlib import Path
import numpy as np
import late_optic as late
from tools.hcsn.grounded_stem_20261230 import hia_child as h

def encode(prior,patch):
    h.need(len(patch)==len(prior)==32,"shape")
    out=np.zeros((16,12),np.int64)
    for i,(p,k) in enumerate(zip(prior,patch)):
        h.need(type(p) is int and type(k) is int and 0<p<12 and 0<=k<=65536,"count")
        out[i//2,i%2]=p
        for j in range(5):
            out[i//2,2+5*(i%2)+j]=(k//(13**j))%13
    for i in range(0,16,2):
        h.need(patch[i]+patch[i+1]==patch[i+16]+patch[i+17] and
               patch[i]>=patch[i+16] and prior[i]>=prior[i+16],"nesting")
    h.need(np.all(out[:,0]+out[:,1]==12),"prior")
    return out

def decode(x):
    h.need(x.shape==(16,12) and np.all((0<=x)&(x<=12)),"digit")
    return [sum(int(x[i//2,2+5*(i%2)+j])*13**j for j in range(5)) for i in range(32)]

def run_pred(weights,frozen,prior,patch):
    a,b=late.parents(weights,frozen)
    z=np.c_[np.zeros((1017,12),np.int64),b.writable.astype(np.int64)]
    z[160:176,:12]=encode(prior,[0]*32)
    base=h.m.Bank(weights,h.SCALE,z)
    c=h.fork(base)
    blank=base.digest()
    h.need(c.out.indices(1024)[0]==34 and c.digest()==blank,"reserve")
    def sweep(name,t):
        table=encode(prior,t)
        c.writable[160:176,:12]=table
        z[160:176,:12]=table
        q,err,_=h.read(c)
        h.need(np.array_equal(q,z) and c.actions()==frozen['act'],"whole bank")
        v=q[160:176,:12]
        observed=decode(v)
        h.need(observed==t and v[:,:2].ravel().tolist()==prior,"digits")
        ratios=[[prior[i]+observed[i],12+observed[i]+observed[i+1]] for i in range(0,32,2)]
        return dict(name=name,raw=c.digest(),error=err,ratios=ratios,
                    nonzero=int(np.count_nonzero(v)),delta=int(np.count_nonzero(v[:,2:])))
    before=sweep("prior",[0]*32)
    candidate=sweep("candidate",patch)
    one=late.measure(b,c,slice(34,46),slice(167,183),c.writable[:,:12])
    both=late.measure(a,c,slice(34,57),slice(151,183),c.writable[:,:23])
    rollback=sweep("undo",[0]*32)
    replay=sweep("redo",patch)
    h.need(blank==before["raw"]==rollback["raw"]==base.digest(),"undo")
    h.need(replay["raw"]==candidate["raw"]!=blank and a.digest()==frozen['old'] and
           b.digest()==frozen['pin'],"replay")
    return dict(numpy=np.__version__,layers=c.cfg.layers,events=sum(patch)//2,
                old=frozen['old'],optical=frozen['pin'],act=frozen['act'],writes=[before,candidate,rollback,replay],
                logical=list(c.writable.shape),one=one,both=both,device_actions=0)

if __name__=='__main__':
    p=h.frozen('lifetime_results.json')
    print(json.dumps(run_pred(Path(sys.argv[1]),late.source(),p['prior'],p['patch']),sort_keys=True))
