"""Post hoc finite precision collision. Information bounds ignore all unassigned output coordinates."""
import json,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from controls import Hcsn,DT,tier,bank,need
def impossible():
    lab=tier.oracle().astype(int)
    masks=((np.arange(1<<11)[:,None]>>np.arange(11))&1)
    capacity=[]
    for j in range(128):
        bits=lab[:,j]
        good=~(((masks@(bits>0))>0)&((masks@(bits<0))>0)).any(1)
        n=masks.sum(axis=1)
        capacity.append(int(n[good].max()))
    mx=np.bincount(capacity,minlength=12)
    wrong=np.minimum((lab>0).sum(0),(lab<0).sum(0)).sum()
    return dict(maximum_feasible_addresses=sum(capacity),capacity_histogram=mx.tolist(),
                maximum_role_only=int((lab[:,:,:5]>0).sum(0).max(axis=1).sum()),
                minimum_signed_bit_errors=int(wrong),independent_of_query=False)
def trace():
    h=Hcsn()
    A,H,bias,time,scale=h.layout
    x,y=bank.events(11)
    raw=x.astype(DT)
    source=raw/np.sqrt((raw*raw).sum(1,keepdims=True)/h.d+np.float32(1e-6))
    drive=source[:,:27]@A.T
    dt=np.float32(.05)+np.float32(.95)/(1+np.exp(-time))
    a=b=np.full_like(drive,.5)
    b,a=bank.step(drive,dt,b,a)
    zero=np.zeros_like(b)
    off=[]
    first={}
    hi,lo=np.full(2,.5),np.full(2,.5)
    hi,lo=bank.advance(np.array([.8,0.]),hi,lo,.35)
    hidden=[]
    for gaps in range(65):
        b,a=bank.step(zero,dt,b,a)
        hi,lo=bank.advance(np.zeros(2),hi,lo,.35)
        # All intermediate dummy events, then the zero-drive last query.
        # This equality tests all 1,408 active channels in every source row, before the final gate.
        same={k:bool((v.view('u4')==v[:1].view('u4')).all()) for k,v in [('b',b),('a',a)]}
        lag=dict(gap=gaps,b_delta=float(b[0,0]-b[0,128]),a_delta=float(a[0,0]-a[0,128]),
                 b_delta_f64=float(hi[0]-hi[1]),a_delta_f64=float(lo[0]-lo[1]))
        for k,flag in same.items():
            if flag:first.setdefault(k,gaps)
        if all(same.values()):first.setdefault('both',gaps)
        if same['b'] and not same['a']:hidden.append(gaps)
        if gaps>=44:off.append(lag)
    need(first['b']<first['both']<=64)
    need(lag['a_delta_f64']!=0)
    return dict(first_coincidence=first,b_blind_not_a=hidden,tail=off,
                active_channels=drive.shape[1],sources=drive.shape[0])
if __name__=='__main__':
    print(json.dumps(dict(history=trace(),information=impossible()),indent=1,sort_keys=True))
