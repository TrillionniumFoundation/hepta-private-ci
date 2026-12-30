"""Split the post-venue 0.1B stem. Install an 11-way optical cell in fresh output channels."""
from pathlib import Path
import json,sys
import numpy as np
import hia_child as h
import booking_reg_physical as r
import receipt_pixel as optic
import receipt_hia as decoder

need=h.need
START=144
WIDTH=11
FOCUS=np.s_[START:START+16,:WIDTH]

def previous():
    prior=h.frozen("booking_reg_physical.json")
    venue=h.frozen("venue_physical.json")["path"][-1]
    z=np.c_[np.zeros((1017,5),np.int64),r.expected()]
    z[83:100,1:5]=prior["read"]["table"]
    z[100:100+len(venue["read"]),0]=venue["read"]
    return z,venue["full"],prior["act"]

def run(weights):
    old,pinned,acts=previous()
    parent=h.m.Bank(weights,h.SCALE,old)
    need(parent.digest()==pinned and parent.actions()==acts,'previous 0.1B')
    q,e,latent=h.read(parent)
    need(np.array_equal(q,old),'unmodified field')
    goal=np.c_[np.zeros((1017,WIDTH),np.int64),old]
    base=h.m.Bank(weights,h.SCALE,goal)
    blank=base.digest()
    child=h.fork(base)
    need(child.writable.shape==(1017,971) and child.out.indices(1024)[0]==46,'output partition')
    def observe():
        z,err,y=h.read(child)
        need(np.array_equal(z,goal) and child.actions()==acts,'logical field or ACT')
        need(np.array_equal(y[:,57:],latent[:,57:]),'prior raw residual')
        mask=np.ones_like(y,dtype=bool)
        mask[:,46:57]=False
        spill=y[mask]-latent[mask]
        leak=dict(count=int(np.count_nonzero(spill)),maximum=float(np.abs(spill).max()))
        p=tuple(tuple(v) for v in z[FOCUS].T.tolist())
        decoder.valid(p)
        hits=0
        abstain=0
        for i,v in enumerate(optic.P.astype(int).tolist()):
            y,_=decoder.run([decoder.Q*a for a in v],p)
            hits+=y[0]==i
            abstain+=y[0]==11
        return dict(full=child.digest(),read=p,unassigned_drift=leak,error=err,own_centers=hits,rejected=abstain)
    empty=observe()
    need(empty['full']==blank and empty['rejected']==WIDTH,'empty')
    def patch(v):
        goal[FOCUS]=child.writable[FOCUS]=v
    patch(optic.P.T)
    edited=observe()
    need(edited['own_centers']==11,'write')
    coords=[[int(i),int(j),int(child.w[h.TENSOR][i,j])]
            for i,j in zip(*np.nonzero(child.w[h.TENSOR]!=base.w[h.TENSOR]),strict=True)]
    need(len(coords)==np.count_nonzero(optic.P),'footprint')
    # Exact intervention, permute two output-class prototypes without touching the decoder.
    flip=optic.P.copy()
    flip[[0,2]]=flip[[2,0]]
    patch(flip.T)
    flipped=observe()
    need(flipped['own_centers']==9 and flipped['rejected']==0,'permutation')
    patch(0)
    need(observe()==empty,'clear')
    patch(optic.P.T)
    need(observe()==edited and parent.digest()==pinned and base.digest()==blank,'replay')
    return dict(parent=pinned,blank=empty,act=acts,edited=edited,flipped=flipped,coordinates=coords,
                shape=list(goal.shape),steps=6,protected_raw_per_step=1017*(1024-57),
                actions=0,rollback=True,replay=True)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
