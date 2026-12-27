"""Check the original traces and score the registered paired cluster contrasts."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from cross_inputs import SEEDS, SPECS, check, settings, plant, scenarios, sha
from cross_measure import ARMS


def arm_values(directory, name, config):
    folder = directory / name
    raw = (folder/"report.json").read_bytes()
    report = json.loads(raw)
    costs = json.loads((folder/"cost.json").read_bytes())
    check(costs["report"] == sha(raw) and report["arm"] == name == costs["arm"])
    rows = iter(report["rows"])
    digest = hashlib.sha256()
    scores = []
    for seed in SEEDS:
        a = np.load(folder/f"{seed}.npy",allow_pickle=False)
        check(a.shape == (64,64,31) and np.isfinite(a).all())
        digest.update(a.astype("<f8").tobytes())
        for j,s in enumerate(scenarios(config,(seed,))):
            row = next(rows)
            check(row[:2] == [seed,j] and row[7] == s.identity())
            trace = a[j,:,:16]
            check(plant.audit_trace(s,dict(trace=trace),config)["all_passed"])
            q = trace[:,13].mean()
            u = (0.9-trace[-1,12])/.9
            loss = trace[:,14].mean()
            val = q+.05*u+.2*loss
            check(np.max(np.abs(np.array(row[2:6])-[val,q,u,loss])) < 1e-12)
            scores.append(row[2:7])
    check(next(rows,None) is None and digest.hexdigest() == report["archived_sha256"])
    check(report["steps"] == 262144)
    costs.update(trace=digest.hexdigest(),max_error=report["max_error"],
                 rollout_cpu_ns=report["rollout_cpu_ns"])
    return np.array(scores).reshape(64,4,4,4,5),costs


def compare(d, family=False):
    check(d.shape==(64,))
    se = float(d.std(ddof=1)/8)
    mean,med = float(d.mean()),float(np.median(d))
    wins,losses = int((d>1e-12).sum()),int((d< -1e-12).sum())
    passed = mean > 3.5*se and (wins>32 if family else med>1e-12)
    return dict(mean=mean,se=se,median=med,w=wins,l=losses,t=64-wins-losses,passed=passed)


def score(path):
    matrix,receipts = {},{}
    config = settings()
    for a in ARMS:
        matrix[a],receipts[a] = arm_values(path,a,config)
    # One scalar per noise/delay/family/seed, then one per family and seed.
    m = {k:v[:,:,:,:,0].mean(axis=(1,2)) for k,v in matrix.items()}
    diff = {k:x-m["split"] for k,x in m.items() if k != "split"}
    main = {k:compare(d.mean(axis=1)) for k,d in diff.items()}
    family = {f:compare(diff["zero"][:,j],True) for j,f in enumerate(SPECS)}
    terms = {k:v.mean(axis=(0,1,2,3)).tolist() for k,v in matrix.items()}
    means = {k:v.mean(axis=0).tolist() for k,v in m.items()}
    gate = all(x["passed"] for x in list(main.values())+list(family.values()))
    block_file = (json.dumps({k:v.tolist() for k,v in m.items()},sort_keys=True,
                             separators=(",",":"),allow_nan=False)+"\n").encode()
    with (path/"cluster_values.json").open("xb") as out:
        out.write(block_file)
    return dict(by_family=means,all_terms=terms,paired=main,family_zero=family,
                gate=gate,blocks_sha256=sha(block_file),receipts=receipts)


if __name__ == "__main__":
    print(json.dumps(score(Path(sys.argv[1])),sort_keys=True,separators=(",",":"),allow_nan=False))
