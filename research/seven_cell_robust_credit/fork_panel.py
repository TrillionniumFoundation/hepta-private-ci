"""Paired two-write, one-read diagnostic for frozen event-stem representations."""
import hashlib
import itertools
import json
import sys
from pathlib import Path

import numpy as np

A,B,C=24,12,48
BLOCKS=A+B+C
DELAYS=(0,4,12,32)
SEEDS=(31872654,31872655,31872656,31872657)
SCALES=("0.1B","0.5B","1B")
RIDGE=(.0001,.01,1.)
ARMS=("current","MEM","MEM_minus_input","hidden","hidden_minus_input",
      "first_state","last_state","across_layers")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(ok):
    if not ok:
        raise ValueError("forked memory measurement")


def generate(seed,delay):
    rng=np.random.Generator(np.random.PCG64(seed))
    template=rng.uniform(-.35,.35,(BLOCKS,delay+3,32)).astype("<f4")
    # Draw all nuisance values independently per block. They are shared
    # within a block even across the two possible terminal questions.
    template[:,2:-1,4:6]=rng.choice([-.75,.75],size=(BLOCKS,delay,2))
    template[:,0,5]=-.75
    template[:,1,5]=.75
    template[:,-1,4]=0.
    x=np.repeat(template[:,None,:,:],8,axis=1)
    keys=list(itertools.product((-1,1),repeat=3))
    for j,(query,first,second) in enumerate(keys):
        x[:,j,0,4]=.75*first
        x[:,j,1,4]=.75*second
        x[:,j,-1,5]=.75*query
    z=x.reshape(BLOCKS,2,4,delay+3,32)
    check((z[:,:,:,2:]==z[:,:,:1,2:]).all())
    check((z[:,0,:,:-1]==z[:,1,:,:-1]).all())
    return np.ascontiguousarray(z)


def label(x):
    # Only the evaluator and explicit two-bit memory receive this history.
    y=np.where(x[:,:,:,-1,5]<0,x[:,:,:,0,4],x[:,:,:,1,4])
    check(np.all(abs(y)==.75))
    z=np.sign(y).astype(np.int8)
    check((z.sum(2)==0).all())
    return z


def panel():
    rows=[]
    for seed,gap in zip(SEEDS,DELAYS,strict=True):
        x=generate(seed,gap)
        labels=label(x)
        check(len({v.tobytes() for v in x[:,0,0,-1]})==BLOCKS)
        rows.append(dict(delay=gap,seed=seed,shape=list(x.shape),inputs=sha(x.tobytes()),
                         labels=sha(labels.tobytes())))
    return dict(cases=rows,splits=[A,B,C],arms=list(ARMS),ridge=list(RIDGE),scales=list(SCALES))


def decode(features,train):
    # Train on A only. Return all B and C scores with no selection.
    check(features.ndim==4 and features.shape[:3]==(BLOCKS,2,4))
    check(train.shape==(A,2,4))
    output=np.empty((len(RIDGE),B+C,2,4),dtype="<f4")
    for q in range(2):
        x=features[:,q].reshape(BLOCKS*4,-1).astype(float)
        x-=x[:4*A].mean(0)
        u=x[:4*A]
        gram=u@u.T
        level=gram.trace()/len(u)
        if level==0:
            output[:,:,q]=0.
            continue
        for k,r in enumerate(RIDGE):
            v=np.linalg.solve(gram+np.eye(len(u))*(r*level),train[:,q].reshape(-1))
            output[k,:,q]=(x[4*A:]@(u.T@v)).reshape(-1,4)
    check(np.isfinite(output).all())
    return output


def scores(raw):
    all_scores=np.frombuffer(raw,dtype="<f4").reshape(len(SCALES),len(DELAYS),len(ARMS),
                                                       len(RIDGE),B+C,2,4)
    check(np.isfinite(all_scores).all())
    out={}
    for i,model in enumerate(SCALES):
        entries=[]
        for j,(seed,gap) in enumerate(zip(SEEDS,DELAYS,strict=True)):
            y=label(generate(seed,gap))[A:]
            measured=all_scores[i,j]
            decisions=np.where(measured>0,1,-1)
            right=decisions==y
            fit=right[:,:,:B].sum((2,3,4))
            # Highest regularization wins ties on B. No C result is used here.
            pick=len(RIDGE)-1-fit[:,::-1].argmax(1)
            selected=right[np.arange(len(ARMS)),pick,B:]
            hit=selected.sum((2,3))
            total=hit.sum(1)
            check(np.all(hit[0]==4))
            gain=(hit[ARMS.index("first_state")].astype(float)-4)/8
            diff=(hit[ARMS.index("first_state")].astype(float)-hit[ARMS.index("MEM")])/8
            summary=lambda v:[float(np.mean(v)),float(np.std(v,ddof=1)/np.sqrt(len(v)))]
            margins=[summary(gain),summary(diff)]
            entries.append(dict(delay=gap,correct=total.tolist(),per_key=selected.sum((1,3)).tolist(),
                                validation=fit.tolist(),lambda_index=pick.tolist(),
                                correct_per_block=hit.tolist(),vs_half_and_mem=margins,
                                passes=all(m>.10 and m>3.5*s for m,s in margins)))
        out[model]=entries
    return out


if __name__=="__main__":
    report=panel() if len(sys.argv)==1 else scores(Path(sys.argv[1]).read_bytes())
    print(json.dumps(report,separators=(",",":"),sort_keys=True,allow_nan=False))
