"""Verify the exact open-loop error decomposition before range clamping."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import data,PREFIX
from joint.study import save
from joint.check import read
from .codec import terms,DT,EPS,GAIN,open_loop,inverse,quantize,restore
from .compare import HERE


def components(x,mode,k,span,bits):
    start=x[:,0]
    z=open_loop(x,mode,k,None)
    d=restore(quantize(z,span,bits),span,bits)
    pred=start[:,None]+np.cumsum(inverse(d,mode,GAIN)/k,axis=1)
    h=terms(np.zeros_like(start),mode,GAIN)[1]
    hx=h
    def prev(s):
        return np.concatenate([np.zeros_like(s[:,:1]),s[:,:-1]],axis=1)
    s,sd=prev(z),prev(d)
    K,r,*_=terms(s,mode,GAIN)
    Kd,rd,*_=terms(sd,mode,GAIN)
    r,rd=np.broadcast_to(r,s.shape),np.broadcast_to(rd,s.shape)
    slow=[]
    for t in range(11):
        h=h+DT*EPS*(r[:,t]-h)
        hx=hx+DT*EPS*(rd[:,t]-hx)
        slow.append((hx-h)/(DT*EPS*k))
    fast=(d-z)/(DT*k)
    restored=np.cumsum(Kd*sd-K*s,axis=1)/k
    adap=np.stack(slow,axis=1)
    total=pred-x[:,1:]
    check=float(np.max(abs(total-fast-restored-adap)))
    assert check<1e-10
    return dict(current=fast,restoring=restored,adaptation=adap,total=total),check


def run(root,out):
    x,_,_=data(root)
    k=.16/np.maximum(np.diff(x[:PREFIX],axis=1).std((0,1)),1.)
    rows=[]
    for r in read(out/'widths.csv'):
        m,b=r['mode'],int(r['bits'])
        if m not in ('hx','poly','leak'):
            continue
        z=np.array([float(r[f'span{i:02}']) for i in range(20)])
        arr,err=components(x[PREFIX:],m,k,z,b)
        for name,sl in [('audio',slice(10)),('video',slice(10,20))]:
            for j in (1,6,11):
                result={k:np.sqrt(np.mean(v[:,j-1,sl]**2))for k,v in arr.items()}
                rows.append(dict(mode=m,bits=b,stream=name,step=j,check=err,**result))
    save(out/'drift.csv',rows)
    print('maximum residual',max(r['check']for r in rows))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    run(args.root,args.output)
