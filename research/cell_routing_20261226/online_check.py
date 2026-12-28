"""Recompute predictions from dense arrays and multiplicative, normalized gates."""
from pathlib import Path
import json
import sys

import numpy as np

from massive_panel import body,digest,require

NAMES=("fixed","live","split","joint","counts","plus_split","plus_joint")
PAIRS=((0,1),(0,1,2),(0,1,3))


def to_ids(text):
    return [1 if t==" " else 2+ord(t)-ord("a") for t in text]


def update(c,a,b,y):
    c[0,a,b,y]+=1
    c[1,0,b,y]+=1
    c[2,0,0,y]+=1


def initialize(panel):
    c=np.zeros((2,3,28,28,28),dtype=np.int64)
    for j,text in enumerate(panel["train"][:96]):
        v=[0,0]+to_ids(text)+[0]
        for a,b,y in zip(v,v[1:],v[2:]):
            update(c[j%2],a,b,y)
    require(c[:,0].sum(axis=(1,2,3)).tolist()==[1730,1701],"split")
    return c


def smoothed(c,a,b):
    q=np.full(28,1./28)
    for z in [c[2,0,0],c[1,0,b],c[0,a,b]]:
        q=(8*q+z)/(8+z.sum())
    return q


def decode(p):
    w=np.fromfile(p,dtype="<f8").reshape(24,3,28,8)
    ab=w[:,0,:,None,:]*w[:,2,None,:,:]
    x=np.einsum("sijd,skd->sijk",ab,w[:,1],optimize=False)
    y=np.sort(x,axis=-1)[...,::-1]
    threshold=((y.cumsum(axis=-1)-1)/np.arange(1,29)).max(axis=-1,keepdims=True)
    return np.maximum(x-threshold,0).mean(axis=0)


def restore(folder,c):
    a,b,j=[decode(folder/k) for k in ("model0.bin","model1.bin","joint.bin")]
    n=c[:,0].sum(axis=-1,keepdims=True)+1
    split=(n[0]*a+n[1]*b)/n.sum(axis=0)
    return split,j


def assess(texts,init,neural,ref):
    hist=init.copy()
    gates=[[np.full(len(s),1/len(s)) for s in PAIRS] for _ in range(3)]
    loss=np.zeros((3,7))
    hits=np.zeros(7,dtype=np.int64)
    tokens=hits.copy()
    complete=hits.copy()
    trace=[]
    def predict(a,b):
        n=init[0,a,b].sum()
        group=0 if n==0 else 2 if n>=8 else 1
        q=np.stack((smoothed(init,a,b),smoothed(hist,a,b),neural[0][a,b],neural[1][a,b]))
        mix=np.stack([g@q[list(s)] for g,s in zip(gates[group],PAIRS,strict=True)])
        return group,np.vstack((q,mix))
    for text in texts:
        seq=[0,0]+to_ids(text)+[0]
        rows=[]
        rollout=None
        for i in range(len(seq)-2):
            a,b,y=seq[i:i+3]
            if i==2 and len(text)>=7:
                rollout={}
                for j,k in enumerate(NAMES):
                    u,v=a,b
                    z=[]
                    for _ in range(5):
                        q=predict(u,v)[1][j]
                        u,v=v,int(q.argmax())
                        z.append(v)
                    rollout[k]=z
                    tokens[j]+=sum(u==v for u,v in zip(z,seq[4:9],strict=True))
                    complete[j]+=int(z==seq[4:9])
            idx,pred=predict(a,b)
            best=pred.argmax(axis=1)
            hits+=best==y
            rows.append([idx,best.tolist()])
            # Equivalent scalar loss, with no one-hot construction.
            delta=(np.einsum("ij,ij->i",pred,pred)+1.)*.5-pred[:,y]
            loss[idx]+=delta
            for gate,arms in zip(gates[idx],PAIRS,strict=True):
                gate*=np.exp(-delta[list(arms)]/2)
                gate/=gate.sum()
            update(hist,a,b,y)
        trace.append(digest([rows,rollout]))
    actual=np.array([[row[k] for k in NAMES] for row in ref["totals"]])
    gate_err=max(float(np.abs(gates[i][j]-np.asarray(ref["limits"][k]["weights"][i])).max())
                 for i in range(3) for j,k in enumerate(NAMES[4:]))
    loss_err=float(np.abs(actual-loss).max())
    require(loss_err<1.e-8 and gate_err<1.e-10,"numerics")
    same=digest(trace)==ref["digest"]
    diff={k:[int(v[j])-ref["result"][k][tag] for tag,v in
             (("hits",hits),("symbols",tokens),("exact",complete))] for j,k in enumerate(NAMES)}
    return dict(trace=same,counts=diff,max_group_loss_error=loss_err,max_gate_error=gate_err)


def run(panel,stream,folder):
    c=initialize(json.loads(panel.read_text()))
    neural=restore(folder,c)
    record=json.loads((folder/"online_trial.json").read_text())
    z={k:assess(v,c.sum(axis=0),neural,record["results"][k])
       for k,v in json.loads(stream.read_text()).items()}
    sys.stdout.buffer.write(body(z)+b"\n")
    require(all(x["trace"] and all(not any(v) for v in x["counts"].values())
                for x in z.values()),"decisions")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
