"""Stable deterministic DPCM tie rule using exact integer code sums."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save
from sender.compare import readout
from sparse.channel import settings,select,encode,DT
from sparse.packet import BUDGETS,pack,unpack
from .study import HERE,PERTURB,VARIANTS
from .certificate import recover_parameters


def cumulative(x,k,w,b,priority):
    limit,bits,_=b
    L=1<<bits
    C=np.zeros_like(x[:,0],dtype=np.int32)
    seq=[];amplitudes=[]
    step=DT*k/w
    for j in range(1,x.shape[1]):
        d=(x[:,j]-x[:,0])*step-C/L
        candidate=np.clip(np.floor((1.+d)*(L//2)),0,L-1).astype('u1')
        odd=2*candidate.astype(np.int32)+1-L
        gain=priority*(w/DT)**2*(d*d-(d-odd/L)**2)
        active=select(gain,limit)
        C+=active*odd
        seq.append(active);amplitudes.append(candidate)
    mask=np.stack(seq,axis=1)
    code=np.stack(amplitudes,axis=1)
    pkt=pack(x[:,0],mask,code,b)
    start,m,q=unpack(pkt,b)
    assert np.array_equal(m,mask) and np.array_equal(q[m],code[m])
    count=np.cumsum(m*(2*q.astype(np.int32)+1-L),axis=1)
    y=start[:,None]+count/(L*step)
    return np.concatenate([start[:,None],y],axis=1).clip(0.,255.),m,q


def study(root,out):
    x,y,_=data(root)
    n=PREFIX
    k=.16/np.maximum(np.diff(x[:n],axis=1).std((0,1)),1.)
    table=read(out/'parameters.csv')
    records=[]
    for b in BUDGETS:
        w0=settings(x[:n],'dpcm',b[1],k)
        for variant in VARIANTS:
            for arm in PERTURB:
                theta,t,q=recover_parameters(table,'dpcm',b,variant,arm)
                assert not q.any()
                w=w0*np.exp(t)
                priority=np.exp(theta)
                z,m,c=cumulative(x,k,w,b,priority)
                am,ac,_=encode(x,'dpcm',k,w,b,priority)
                changed=(am!=m)|(am&(ac!=c))
                changed_steps=changed.any(-1)
                clips=np.flatnonzero(changed_steps.any(1))
                first=changed_steps[clips].argmax(1)
                L=1<<b[1]
                odd=m*(2*c.astype(np.int32)+1-L)
                prev=(np.cumsum(odd,axis=1)-odd)[clips,first]
                ties=(x[clips,1+first]==x[clips,0])&(prev%2==0)&(abs(prev)<L)
                changed_both=m[clips,first]&am[clips,first]&changed[clips,first]
                tie_ref=np.any(ties&changed_both,axis=1)
                same_selection=np.all(m[clips,first]==am[clips,first],axis=1)
                pred=readout(z,y[:n])
                label=pred.argmax(1)
                if arm=='reference':
                    m0,c0,lab0=m,c,label
                records.append(dict(limit=b[0],temp=variant,arm=arm,correct=np.sum(label==y[n:].argmax(1)),
                    risk=np.sum((pred-y[n:])**2,axis=1).mean(),train_changed=np.sum(clips<n),
                    test_changed=np.sum(clips>=n),first_at_tie=tie_ref.sum(),same_address=same_selection.sum(),
                    packet_change=np.sum(np.any((m[n:]!=m0[n:])|(c[n:]!=c0[n:]),axis=(1,2))),
                    label_change=np.sum(lab0!=label)))
    save(out/'integer.csv',records)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    study(args.root,args.output)
