"""Audit released-weight cursor tapes with paired, synchronized NFE budgets."""
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json
import sys

import numpy as np

HASH = "d3366248cae386a7edaf38a963c566ec4394f9ad45912f18ca4b710ea7669cf3"


def risk(d):
    # D has shape (3,batch,dim). A request is served under all three conditions.
    l = (d*d).mean(-1)
    score = .5*(l.mean(0)+l.max(0))
    maximum = score.max()
    return float(maximum + np.log(np.exp(2*(score-maximum)).mean())/2)


def feedback(total, initial, step):
    if total<3 or total>75:
        raise ValueError("one observation per condition, max 25 steps")
    count = [0,0,0]
    x = [initial.copy() for _ in count]
    gains = np.full(3,np.inf)
    for _ in range(total):
        j = int(np.argmax(gains))
        old = x[j]
        x[j] = step(j)
        count[j] += 1
        # Local increment held fixed for every unobserved interval.
        gains[j] = ((2*(25-count[j])-1)*np.mean((x[j]-old)**2)
                    if count[j]<25 else -np.inf)
    return count,np.array(x)


def panel(traj,total):
    end = traj[:,-1]
    cursor = np.zeros(3,int)
    def step(j):
        cursor[j] += 1
        return traj[j,cursor[j]].copy()
    count,output = feedback(total,traj[0,0],step)
    assert count == cursor.tolist()
    fixed = [total//3]*3
    def evaluate(steps):
        return risk(traj[np.arange(3),steps]-end)
    assert abs(evaluate(count)-risk(output-end))<1e-12
    choices = [(a,b,total-a-b) for a in range(1,26) for b in range(1,26) if 1<=total-a-b<=25]
    best,oracle = min((evaluate(w),w) for w in choices)
    return dict(batch_nfe=2*total,balanced=fixed,observed=count,oracle=oracle,
                choices=len(choices),balanced_risk=evaluate(fixed),observed_risk=evaluate(count),
                oracle_risk=best)


def analyze(file):
    if sha256(file.read_bytes()).hexdigest()!=HASH:
        raise ValueError("alternate trace pack")
    with np.load(file,allow_pickle=False) as data:
        paths = [data[f"case{i}__trajectory"] for i in range(4)]
        for i,t in enumerate(paths):
            assert np.array_equal(t[0],data["initial_noise"])
            assert np.array_equal(t[-1],data[f"case{i}__cursor"])
            assert np.array_equal(t[-1],data[f"case{i}__reference"])
            assert np.isfinite(t).all()
        gaps = {}
        for i,j in combinations(range(4),2):
            gaps[f"{i}-{j}"] = np.linalg.norm(paths[i][-1,:,0].astype(float)-paths[j][-1,:,0],axis=1).tolist()
        arr = np.stack(paths[:3]).astype(float)[:,:,:,0,:]
    return dict(source_sha256=HASH, identical_initial=True, exact_endpoint_checks=4,
                l2_endpoint_distance=gaps,panels=[panel(arr,n) for n in [15,30,45,60,75]])


if __name__=="__main__":
    print(json.dumps(analyze(Path(sys.argv[1])),indent=2,allow_nan=False))
