"""Post-hoc identified set. Use the same fraction and endpoints in C and F.
Includes all ties, not just an arbitrary representative of a C action region.
"""
from itertools import combinations
from pathlib import Path
import json
import sys
import numpy as np
from scipy.special import softmax
from sweep import load,fit,forward,settle,action,crossings
from joint import anchors
from mixtures import saddle


def evaluate(path):
    m = load(path)
    prior,models = fit(m)
    probs = {k:softmax(forward(m,x),axis=1) for k,(x,_) in models.items()}
    probs['prior'] = np.broadcast_to(prior,m['z'].shape)
    ci,cp,cy = anchors(m,probs,1)
    fi,fp,fy = anchors(m,probs,2)
    masks = {}
    cseen,fseen,both = set(),set(),set()
    pairs = 0
    for left,right in combinations(cp,2):
        a = np.concatenate([cp[left],fp[left]])
        b = np.concatenate([cp[right],fp[right]])
        grid = crossings(a,b)
        C = action(ci,cp[left],cp[right],grid)
        F = action(fi,fp[left],fp[right],grid)
        npairs = np.unique(np.hstack([C,F]),axis=0)
        zc = settle(npairs[:,:120],cy).sum(2)
        good = ((zc[:,:,3]==0)&(zc[:,:,0]>0)&(zc[:,:,1]>0)).all(1)
        pairs += int(good.any())
        for acts in npairs[good]:
            cseen.add(acts[:120].tobytes())
            fseen.add(acts[120:].tobytes())
            both.add(acts.tobytes())
    paths = np.frombuffer(b''.join(sorted(fseen)),dtype=np.int8).reshape(-1,120)
    sums = settle(paths,fy).sum(2)
    nominal = sums[:,5]
    complete = (sums[:,:,3]==0).all(1)
    v = dict(feasible_edges=pairs,C_unique=len(cseen),CF_unique=len(both),F_unique=len(fseen),
        all_lags_complete=int(complete.sum()),best_nominal_ndu_upper=float(nominal[:,2].max()),
        nominal_ndu_hi_below_zero=int((nominal[:,2]<0).sum()),
        robust_count=int((complete&(sums[:,:,:2]>0).all((1,2))).sum()),
        nominal_complete=int((nominal[:,3]==0).sum()),min_nominal_holes=int(nominal[:,3].min()),
        min_total_holes_over_lags=int(sums[:,::4,3].sum(1).min()))
    if complete.any():
        d = saddle(sums[complete,:,:2].reshape(int(complete.sum()),-1))
        v['randomized_bounds']=[d['verified_lower'],d['verified_upper']]
    assert v['C_unique']==59 and v['robust_count']==0
    return v


if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1])),indent=2,allow_nan=False))
