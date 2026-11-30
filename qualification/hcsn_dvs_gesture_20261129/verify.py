"""Verify all aggregated results from preserved held logits and score-group IDs."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp

ARMS=('credit_loss','american_put','off','lif','attention','ridge')
SEEDS=(71,137,263)


def check_scores(folder):
    report=json.loads((folder/'RESULTS.json').read_text())
    pred=folder/'held_logits.npz'
    with pred.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==report['scores_sha256']
    with np.load(pred,allow_pickle=False) as f:
        y=f['y'];u=f['subjects'];keys=f['ids'];lights=f['lighting']
        assert len(y)==len(set(keys))==len(u)==len(lights)==report['test_source']['clips']
        assert set(y)==set(range(11)) and set(u)==set(report['subjects']) and len(set(u))==6
        assert set(f.files)=={'y','subjects','ids','lighting'}|{f's{s}_{n}' for s in SEEDS for n in ARMS}
        err=0.;grid={}
        for n in ARMS:
            times=[]
            for s in SEEDS:
                ref=report['per_seed'][str(s)][n]
                z=f[f's{s}_{n}'];assert z.shape==(len(y),11) and np.isfinite(z).all()
                hit=(z.argmax(1)==y)
                loss=float((logsumexp(z,axis=1)-z[np.arange(len(y)),y]).mean())
                row=[]
                for field,g in [('by_subject',u),('by_class',y)]:
                    for key in sorted(set(g)):
                        mask=g==key;den=int(mask.sum());num=int(hit[mask].sum());value=num/den
                        assert [num,den]==[ref[field][str(key)]['hit'],ref[field][str(key)]['n']]
                        if field=='by_subject': row.append(value)
                metrics={'nll':loss,'accuracy':float(hit.mean()),'subject_balanced_accuracy':float(np.mean(row))}
                err=max(err,max(abs(ref[k]-v) for k,v in metrics.items()))
                grid[(s,n)]=row;times.append(metrics)
            for k in times[0]:
                err=max(err,abs(report['mean'][n][k]-np.mean([v[k] for v in times])))
    pending={}
    for n,row in report['pairwise'].items():
        d=np.mean([np.subtract(grid[s,'american_put'],grid[s,n]) for s in SEEDS],axis=0)
        p=sum(abs(sum(gi*vi for gi,vi in zip(sign,d))/6.)+1e-12>=abs(sum(d)/6.)
              for sign in itertools.product((-1,1),repeat=6))/64
        assert np.allclose(d,row['put_minus_comparator_by_subject'],atol=1e-13,rtol=0)
        err=max(err,abs(p-row['p']),abs(row['mean']-d.mean()))
        pending[n]=p
    assert set(pending)==set(ARMS)-{'american_put'}
    prev=0.
    for i,n in enumerate(sorted(pending,key=pending.__getitem__)):
        prev=max(prev,min(1.,pending[n]*(len(pending)-i)))
        err=max(err,abs(report['pairwise'][n]['holm_p']-prev))
    assert err<1.e-12,err
    return dict(check='all held logits, grouped and paired effects reproduced',max_absolute_error=err,
                observations=len(y),subjects=len(set(u)),seeds=len(SEEDS),arms=len(ARMS),
                held_top1_by_arm={k:v['subject_balanced_accuracy'] for k,v in report['mean'].items()})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    a=ap.parse_args()
    print(json.dumps(check_scores(a.folder),indent=2,allow_nan=False))
