"""Training-only codebooks and physical receiver, with independently reconstructed bytes."""
import argparse
import hashlib
import itertools
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'wire'))
import study
from codec import bitstream_roundtrip

PROTOCOL = '075455f09da2cc522e0ad4a682fc9bbaf5fdb202724d2ff83e46b2885749bfbc'
LOW, HIGH = np.log1p(-study.GAIN), np.log1p(study.GAIN)
ARMS = ('dense','scalar','vector','predictive')


def fit_book(x, k, rng):
    rows = [x[rng.integers(len(x))]]
    nearest = np.full(len(x), np.inf)
    for _ in range(k-1):
        np.minimum(nearest, np.sum((x-rows[-1])**2,axis=1),out=nearest)
        rows.append(x[rng.choice(len(x),p=nearest/nearest.sum())])
    centers = np.array(rows)
    for _ in range(18):
        assigned = cdist(x,centers,'sqeuclidean').argmin(1)
        for i in range(k):
            take = assigned==i
            if np.any(take):
                centers[i] = x[take].mean(0)
    return centers.astype('<f4')


def group_layout(arm, bits):
    if arm in ('dense','scalar'):
        return [(slice(i,i+1),bits//6) for i in range(6)]
    size = 6 if bits==6 else 3
    return [(slice(i,i+size),6) for i in range(0,6,size)]


def previous(walls):
    return np.concatenate((np.zeros_like(walls[:,:1]),walls[:,:-1]),axis=1)


def affine(previous_step, a):
    if a is None: return np.zeros_like(previous_step)
    return previous_step@a[:-1].astype(float) + a[-1].astype(float)


def reconstruct_word(word, prev, model, groups):
    row = np.empty_like(prev)
    unused = word.copy()
    for book, (sl, bits) in zip(model['books'],groups,strict=True):
        row[:,sl] = book[(unused & ((1<<bits)-1)).astype(int)]
        unused = unused>>bits
    assert not unused.any()
    return np.clip(row+affine(prev,model['affine']),LOW,HIGH)


def encode(x, model, groups):
    prev = np.zeros_like(x[:,0])
    words=[]
    for row in x.transpose(1,0,2):
        diff=row-affine(prev,model['affine'])
        word=np.zeros(len(row),dtype=np.uint64)
        shift=0
        for book,(sl,bits) in zip(model['books'],groups,strict=True):
            field=cdist(diff[:,sl],book,'sqeuclidean').argmin(1)
            word |= field.astype(np.uint64)<<shift
            shift += bits
        prev=reconstruct_word(word,prev,model,groups)
        words.append(word)
    return np.stack(words,axis=1)


def decode(words, model, groups):
    prev=np.zeros((len(words),6))
    out=[]
    for word in words.T:
        prev=reconstruct_word(word,prev,model,groups)
        out.append(prev)
    return np.stack(out,axis=1)


def train(x, arm, bits, seed):
    groups=group_layout(arm,bits)
    if arm=='dense':
        return dict(affine=None,books=[np.linspace(LOW,HIGH,2**b,dtype='<f4')[:,None] for _,b in groups])
    prior=previous(x)
    for iteration in range(3 if arm=='predictive' else 1):
        rng=np.random.default_rng(seed+iteration)
        a=None
        if arm=='predictive':
            d=np.column_stack((prior.reshape(-1,6),np.ones(x.shape[0]*x.shape[1])))
            gram=d.T@d+1.e-4*np.diag([1]*6+[0])
            a=np.linalg.solve(gram,d.T@x.reshape(-1,6)).astype('<f4')
        residual=(x-affine(prior,a)).reshape(-1,6)
        model=dict(affine=a,books=[fit_book(residual[:,sl],2**b,rng) for sl,b in groups])
        if iteration<2 and arm=='predictive':
            prior=previous(decode(encode(x,model,groups),model,groups))
    return model


def run(args):
    study.checked(HERE/'PROTOCOL.md',PROTOCOL)
    tr,te=study.speech(args.corpus)
    held_y=np.arange(2200)//220
    out=args.out
    out.mkdir(exist_ok=True,parents=True)
    summary={}
    for seed in study.SEEDS:
        folder=args.parents/f'hcsn-uci-speech-{seed}'/'speech-result'
        cells,w,b=study.read_weights(folder/'original.pt',seed)
        ids=np.load(study.checked(folder/'training_ids.npy',study.IDS[seed])).ravel()
        uniq,rev=np.unique(ids,return_inverse=True)
        n=len(uniq)
        wires=study.trajectory(np.concatenate((tr[uniq],te)),cells[0],study.GAIN)[:,:,:6]
        results={};predictions={'truth':held_y.astype('u1')}
        parameters={}
        for arm,bits in itertools.product(ARMS,(6,12)):
            label=f'{arm}-{bits}'
            start=time.perf_counter()
            groups=group_layout(arm,bits)
            model=train(wires[:n][rev],arm,bits,seed)
            training_s=time.perf_counter()-start
            arrays=model['books']+([model['affine']] if model['affine'] is not None else [])
            for i,a in enumerate(arrays): parameters[f'{label}_{i}']=a
            start=time.perf_counter()
            words=encode(wires,model,groups)
            word_bytes=bitstream_roundtrip(words,bits)
            assert np.array_equal(words,word_bytes)
            reconstructed=decode(word_bytes,model,groups)
            infer_s=time.perf_counter()-start
            z=study.trajectory(reconstructed,cells[1],study.GAIN)[:,:,:6].reshape(len(words),-1)
            head=study.fit(z[:n][rev],ids//660)
            logits=study.scores(z[n:],head); pred=logits.argmax(1); predictions[label]=pred.astype('u1')
            hits=(pred==held_y).reshape(10,22,10).mean((0,2))
            count=0 if arm=='dense' else sum(a.nbytes for a in arrays)
            results[label]=dict(**study.summarize(logits,held_y),per_speaker=hits.tolist(),
                wire_rmse=float(np.sqrt(np.mean((reconstructed[n:]-wires[n:])**2))),
                stream_bytes_per_utterance=bits,shared_parameter_bytes=count,
                codebook_fit_s=training_s,encode_decode_s=infer_s,
                unique_supervised_train_examples=n,training_exposures=len(ids))
            print(seed,label,results[label]['accuracy'],flush=True)
            if arm=='dense' and bits==12 and args.prior:
                with np.load(args.prior/f'predictions-{seed}.npz') as orig:
                    assert np.array_equal(pred,orig['dense-12-adapted'])
        np.savez_compressed(out/f'held-{seed}.npz',**predictions)
        np.savez_compressed(out/f'codebooks-{seed}.npz',**parameters)
        summary[seed]=results
    (out/'scores.json').write_text(json.dumps(summary,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for a in ('parents','corpus','out','prior'): p.add_argument('--'+a,type=Path,required=a!='prior')
    run(p.parse_args())
