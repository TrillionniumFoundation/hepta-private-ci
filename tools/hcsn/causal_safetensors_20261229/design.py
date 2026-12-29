"""Direct PFT edits for the first LEARN channel. CPU, no labels or optimization loop."""
import argparse
from pathlib import Path
import json
import numpy as np
from tensor import encode,sha,check,verified_model
from program import episodes, prompts
from protected import edit

ROW=24
LIMIT=64.
RATE=.0625


def probes():
    a=np.zeros((9,1,32),'f')
    a[:,:,4]=1
    a[:,0,0]=[1,-1,1,-1,1,-1,0,0,0]
    a[:,0,8]=[-1,1,1,-1,0,0,1,-1,0]
    return a


def holdout():
    a=np.repeat(episodes(602419,128,1),4,axis=0)
    a[:,0,4]=1
    a[:,0,0]=np.tile([.5,-.5,.5,-.5],128)
    a[:,0,8]=np.tile([-.75,.75,.75,-.75],128)
    return a


def regularized(w,h,k,x):
    u=np.vstack((h,k)).astype('d')
    b=np.zeros(len(u))
    b[:2]=RATE
    l,s,v=np.linalg.svd(u,full_matrices=False)
    r=int((s>s.max()*1e-11).sum())
    vr=v[:r]
    delta=vr.T@((l[:,:r].T@b)/s[:r])
    check(np.max(abs(u@delta-b))<1e-7,'incompatible')
    m=x.astype('d')/np.sqrt(len(x))
    j=m-(m@vr.T)@vr
    # Woodbury form. Protect the equation rows once more after solving.
    step=j.T@np.linalg.solve(j@j.T+.001*np.eye(len(j)),m@delta)
    delta-=step-vr.T@(vr@step)
    return (w.astype('d')+delta).astype('<f4')


def run(size,out):
    m=verified_model(size)
    ind=np.arange(512)*m.d//512
    h=m.run(probes())[0][:,0]
    keep=np.vstack((h[2:],m.run(prompts()[:,:2])[0].reshape(-1,m.d+1)))
    bg=m.run(episodes(62209,128,1))[0][:,0]
    x=holdout()
    query=m.run(x)[0][:,0]
    expected=RATE*np.maximum(0,-x[:,0,0]*x[:,0,8])
    w=m.head[ROW,ind]
    a,b=h[:2,ind],keep[:,ind]
    target=(a.astype('d')@w.astype('d')+RATE)[:,None]
    plain,log=edit(w[None],a,target,b,max_norm=LIMIT)
    out.mkdir(exist_ok=False)
    parent=encode(m.head)
    with (out/'base.safetensors').open('xb') as f:f.write(parent)
    def score(diff):
        err=abs(diff-expected)
        return dict(mae=float(err.mean()),worst=float(err.max()),
                    inactive=float(abs(diff[expected==0]).mean()),
                    active=float(err[expected>0].mean()),
                    negative=int((diff[expected>0]<0).sum()),overshoot=int((diff>RATE).sum()))
    records={'base':score(np.zeros(512)),'rule':score(expected)}
    for name,row in [('minimum',plain[0]),('background',regularized(w,a,b,bg[:,ind]))]:
        arr=m.head.copy()
        arr[ROW,ind]=row
        raw=encode(arr)
        d=arr.astype('d')-m.head
        norm=float(np.linalg.norm(d))
        changes=int(np.count_nonzero(d))
        check(np.array_equal(np.where((d!=0).any(1))[0],[ROW]),'isolation')
        delta=d[ROW]
        err=float(abs(h[:2]@delta-RATE).max())
        leak=float(abs(keep@delta).max())
        check(max(err,leak)<2e-5 and norm<=LIMIT and changes<=512,'stored constraints')
        with (out/(name+'.safetensors')).open('xb') as f:f.write(raw)
        records[name]=dict(**score(query@delta),l2=norm,changed=changes,sha256=sha(raw),
                           protected=leak,anchor=err,background_fit_mae=float(abs(bg@delta).mean()))
    result=dict(size=size,base=sha(parent),row=ROW,columns=512,keep=len(b),rank=log['keep_rank'],
                targets=2,probes=512,records=records,authority='DENY_ALL',executed=0)
    with (out/'record.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False)
    print(size,records,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=['0.1B','0.5B','1B'])
    p.add_argument('out',type=Path)
    a=p.parse_args()
    run(a.size,a.out)
