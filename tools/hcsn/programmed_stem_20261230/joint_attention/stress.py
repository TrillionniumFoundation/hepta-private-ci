"""Post hoc challenge: true full-width HCSN, 16 wrong and 16 rejected candidates per scale."""
from pathlib import Path
import json,sys,math
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check import prefix_cases
from causal import Net
from field import Field,Reduced,DT,events,bank,HEADS,h,sig


def execute(f,batches):
    g=f.g
    seen=set()
    def linear(x,key):
        assert key not in seen
        seen.add(key)
        return x@f.tensor(key+'.weight').T+f.tensor(key+'.bias')
    x=np.vstack([a.transpose(1,0,2).reshape(-1,32) for a in batches])
    y=linear(x,'input_projection')
    for i in range(g.L):
        tag='blocks.'+str(i)+'.'
        z=y/np.sqrt((y*y).mean(1,keepdims=True)+1e-6)
        drive=linear(z,tag+'drive')
        dt=.05+.95*sig(linear(z,tag+'time'))
        mix=sig(linear(z,tag+'gate'))
        start=0
        for seq in batches:
            n,t=seq.shape[:2]
            b=a=np.full((n,g.W),.5,DT)
            for _ in range(t):
                ix=slice(start,start+n)
                b,a=bank.step(drive[ix],dt[ix],b,a)
                mix[ix]*=6*(b-.375)
                start+=n
        assert start==len(x)
        y+=np.float32(1/math.sqrt(g.L))*linear(mix,tag+'out')
    out=np.hstack([linear(y,'heads.'+name) for name in HEADS])
    assert 2*len(seen)==len(f.catalog) and set(f.catalog)==f.used
    assert out.dtype==DT and np.isfinite(out).all()
    end=0
    results=[]
    for seq in batches:
        end+=len(seq)*seq.shape[1]
        results.append(out[end-len(seq):end])
    return results


def levels(y,target):
    valid=abs(y).min(1)>=.9
    ok=((y>0)==(target>0)).all(1)
    high=abs(y).max(1)>1.1
    return dict(correct=int((valid&ok).sum()),wrong=int((valid&~ok).sum()),
                rejected=int((~valid).sum()),wrongWithCap=int((valid&~ok&~high).sum()),
                correctWithCap=int((valid&ok&~high).sum()),peak=float(abs(y).max()),
                digest=h(y.tobytes()))


def stress(folder,code):
    f=Field(folder,code)
    g=f.g
    tied=Net(f)
    ids,_,_,target,cases=prefix_cases(f)
    all_x=np.concatenate(cases['gap'],axis=1)
    approx=Reduced(f)(all_x)
    reject=abs(approx).min(1)<.9
    wrong=~reject&((approx>0)!=(target>0)).any(1)
    def sample(indices):
        assert len(indices)>=16
        return indices[np.linspace(0,len(indices)-1,16,dtype=int)]
    ix=np.concatenate([sample(np.flatnonzero(wrong)),sample(np.flatnonzero(reject))])
    seq=all_x[ix]
    clean=events(g,ids[ix])
    dense,reset=execute(f,(seq,clean))
    selected=target[ix]
    arms=dict(full=dense,fullReset=reset,contracted=approx[ix],attention=tied(seq))
    out={k:levels(y,selected) for k,y in arms.items()}
    assert out['fullReset']['correct']==len(ix) and out['attention']['correct']==len(ix)
    return dict(tensors=len(f.catalog),selection=ix.tolist(),n=len(ix),inputs=h(seq.tobytes()),
                maxGap=float(abs(dense-approx[ix]).max()),results=out)


if __name__=='__main__':
    print(json.dumps({k:stress(Path(sys.argv[1]),k) for k in ('05','10')},sort_keys=True,indent=2))
