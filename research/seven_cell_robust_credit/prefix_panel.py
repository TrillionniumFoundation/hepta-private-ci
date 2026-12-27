"""Nested-prefix paired shadow trajectory, with no held-out pairing in prediction."""
import json
from pathlib import Path
import sys
import numpy as np

from fork_panel import A,B,C,BLOCKS,DELAYS,RIDGE,SCALES,check,generate as original,label,sha

SEED=97054136
ARMS=("current","first","first_zero","first_mean","first_diff","first_concat","last_diff","MEM_diff")


def generate(t):
    check(t in DELAYS)
    full=original(SEED,max(DELAYS))
    x=np.concatenate((full[:,:,:,:t+2],full[:,:,:,-1:]),axis=3)
    shadow=x.copy()
    shadow[:,:,:,:2,4]=0
    check((shadow==shadow[:,:,:1]).all())
    check(np.array_equal(label(x),label(full)))
    return np.ascontiguousarray(x),np.ascontiguousarray(shadow)


def panel():
    items=[]
    for t in DELAYS:
        x,z=generate(t)
        items.append(dict(gap=t,actual=sha(x.tobytes()),shadow=sha(z.tobytes()),
                          labels=sha(label(x).tobytes()),shape=list(x.shape)))
    return dict(seed=SEED,rows=items,arms=list(ARMS),ridge=list(RIDGE),
                splits=[A,B,C],scales=list(SCALES))


def compare(v,w):
    a=(v.astype(float)-w)/8
    m=a.mean()
    se=a.std(ddof=1)/np.sqrt(len(a))
    return dict(gain=float(m),se=float(se),passed=bool(m>.10 and m>3.5*se))


def contrasts(scores,labels):
    # Each pair is an intervention in the generator. Never center on test
    # blocks to obtain a prediction. This decomposition is post hoc.
    check(scores.shape==labels.shape==(C,2,4))
    other=labels[:,::-1]
    basis=np.stack([np.ones_like(other),labels,other,labels*other])
    v=np.mean(scores.astype(float)[None]*basis,axis=3)
    recon=np.sum(v[:,:,:,None]*basis,axis=0)
    check(np.allclose(recon,scores,atol=1e-12,rtol=1e-12))
    certified=(v[1]>np.abs(v[[0,2,3]]).sum(0))
    check(not np.any(certified & np.any((scores>0)!=(labels>0),axis=2)))
    return dict(rms=np.sqrt((v*v).mean(axis=(1,2))).tolist(),
                oriented=int((v[1]>0).sum()),certified=int(certified.sum()),
                target_mean=float(v[1].mean()))


def score(raw):
    a=np.frombuffer(raw,dtype="<f4").reshape(3,4,len(ARMS),len(RIDGE),B+C,2,4)
    check(np.isfinite(a).all())
    out={}
    for i,name in enumerate(SCALES):
        rows=[]
        for j,t in enumerate(DELAYS):
            y=label(generate(t)[0])[A:]
            scores=a[i,j]
            hit=((scores>0)==(y>0))
            valid=hit[:,:,:B].sum((2,3,4))
            pick=len(RIDGE)-1-np.argmax(valid[:,::-1],axis=1)
            used=scores[np.arange(len(ARMS)),pick,B:]
            correct=((used>0)==(y[B:]>0))
            block=correct.sum((2,3))
            check(np.all(block[[0,2]]==4))
            tests={ARMS[k]:compare(block[4],block[k]) for k in (0,1,3)}
            floor=int(block[4].sum())>=308
            rows.append(dict(gap=t,correct=block.sum(1).tolist(),per_key=correct.sum((1,3)).tolist(),
                             validation=valid.tolist(),lambda_index=pick.tolist(),
                             contrasts=[contrasts(s,y[B:]) for s in used],
                             margins=tests,passed=floor and all(z["passed"] for z in tests.values())))
        out[name]=rows
    return out


if __name__=="__main__":
    r=panel() if len(sys.argv)==1 else score(Path(sys.argv[1]).read_bytes())
    print(json.dumps(r,sort_keys=True,separators=(",",":"),allow_nan=False))
