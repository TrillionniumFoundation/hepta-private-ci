"""Compare held predictions for matched ROCm endpoints, using utterance-level descriptive statistics."""
import json
from pathlib import Path

import numpy as np


ROOT=Path(__file__).resolve().parent
DATA=ROOT/'results'


def load(name):
    with np.load(DATA/name/'held.npz',allow_pickle=False) as arr:
        logits=arr['logits'];y=arr['label']
    assert np.array_equal(y,np.repeat(np.arange(10),220))
    z=logits-logits.max(1,keepdims=True)
    return np.argmax(logits,axis=1), np.log(np.exp(z).sum(1))-z[np.arange(len(y)),y], y


def compare(left,right):
    a,na,y=load(left);b,nb,y2=load(right)
    assert np.array_equal(y,y2)
    return dict(left=left,right=right,left_only_correct=int(np.sum((a==y)&(b!=y))),
                right_only_correct=int(np.sum((a!=y)&(b==y))),
                prediction_disagreements=int(np.sum(a!=b)),mean_nll_difference=float(np.mean(na-nb)),
                per_class_nll_difference=[float(np.mean((na-nb)[y==k])) for k in range(10)])


def main():
    rows=[]
    for seed in (71,137,263):
        for mode,left,right in (('budget','hybrid','bp'),('gate','direct','bp'),('gate','direct','hybrid')):
            rows.append(compare(f'hip-{seed}-{mode}-{left}',f'hip-{seed}-{mode}-{right}'))
    (ROOT/'pairs.json').write_text(json.dumps(rows,indent=2)+'\n')


if __name__=='__main__':main()
