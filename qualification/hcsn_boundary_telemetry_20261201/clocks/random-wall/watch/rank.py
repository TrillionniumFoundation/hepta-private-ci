"""Measure finite-cohort Kendall tau-a by a paired empirical free-wall terminal bit."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from watch import load

def compare(doc,labels,seed):
    # Every stratum contains exactly 10 equally weighted recordings.
    pairs=[]
    for k in sorted(set(labels)):
        group=np.where(labels==k)[0];i,j=np.triu_indices(len(group),1)
        pairs.extend(zip(group[i],group[j]))
    left,right=np.array(pairs).T
    signs=np.sign(doc[left]-doc[right])
    tau=float(np.mean(signs[:,0]*signs[:,1]))
    # Uniform random direction, independent randomized ties.
    positive=np.prod((1-signs)/2,axis=1)
    reverse=np.prod((1+signs)/2,axis=1)
    q=float(np.mean((positive+reverse)/2))
    assert abs(4*q-1-tau)<1e-14
    stratum={str(k):float(np.mean(signs[labels[left]==k,0]*signs[labels[left]==k,1])) for k in sorted(set(labels))}
    rng=np.random.default_rng(seed);panels=[]
    for n in [400,4096,32768]:
        error=[]
        for _ in range(100):
            ids=rng.integers(len(left),size=n);slots=rng.integers(10,size=n)
            sx=signs[ids,:,slots]*rng.choice([-1,1],size=(n,1))
            passed=(sx<0)|((sx==0)&(rng.uniform(size=(n,2))<.5))
            est=4*np.mean(passed.all(1))-1
            error.append(est-tau)
        panels.append(dict(bits=n,panels=100,finite_replay_rmse=np.sqrt(np.mean(np.array(error)**2)),
            theoretical_rmse=4*np.sqrt(q*(1-q)/n),finite_replay_bias=np.mean(error)))
    perms=[]
    for _ in range(10000):
        order=np.arange(len(labels))
        for k in sorted(set(labels)):
            g=np.flatnonzero(labels==k);order[g]=rng.permutation(g)
        yy=np.sign(doc[order[left],1]-doc[order[right],1])
        perms.append(np.mean(signs[:,0]*yy))
    perms=np.array(perms)
    return dict(tau_a=tau,bit_survival=q,exact_identity_error=abs(4*q-1-tau),tau_by_activity=stratum,
        tie_fraction_each=np.mean(signs==0,axis=(0,2)).tolist(),records=len(doc),distinct_window_pairs=int(len(left)*10),
        panel=panels,permutation_p=(1+np.sum(abs(perms)>=abs(tau)))/(len(perms)+1),
        null_q025_q975=np.quantile(perms,[.025,.975]).tolist())

def run(folder):
    out={}
    for i,split in enumerate(['TRAIN','TEST']):
        X,labels=load(folder/f'BasicMotions_{split}.ts');out[split]={}
        for j,pair in enumerate([(0,1),(3,4)]):
            w=X[:,pair].reshape(40,2,10,10)
            maximum=np.max(w[:,:,:,0,None]-w,axis=-1)
            out[split][str(pair)]=compare(maximum,labels,2809913+10*i+j)
    return dict(protocol_sha256=hashlib.sha256(Path(__file__).with_name('RANK_PROTOCOL.md').read_bytes()).hexdigest(),results=out)

if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=2,allow_nan=False))
