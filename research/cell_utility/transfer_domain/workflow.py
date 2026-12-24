"""Materialize only after the local editors have been committed."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from prefix import DOMAINS, read, root, split, task_root
from .adapt import LEVELS, WORKFLOW
from .freeze import HERE, matrix
from .score import decide, evaluate, extract, read_target, readout


def restrict(pred, y, roles, tasks, exclude):
    mask = np.array([k not in exclude for k in tasks],dtype=bool)
    stats = evaluate({k:v[mask] for k,v in pred.items()},y[mask],roles[mask],
                     np.asarray(tasks)[mask],reference="local")
    return dict(tasks=len(set(tasks)-exclude), results=stats)


def assess(episodes, frozen, binary):
    rows,tasks,audit = extract(episodes)
    x, y = matrix(rows)
    overlap = set(tasks).intersection(frozen["keys"])
    report = dict(audit=audit,overlap=len(overlap),task_set=root(sorted(set(tasks))),levels={})
    # Repeated inputs receive the same logits. Pass each distinct feature vector
    # once per head to Rust, restore multiplicity before computing any metric.
    compact, indices = np.unique(x,axis=0,return_inverse=True)
    report["distinct_inputs"] = len(compact)
    for n in LEVELS:
        v = frozen["models"][str(n)]
        pred = {k:decide(readout(binary,w,compact))[indices] for k,w in v.items()}
        pred.update(always_tool=np.ones(len(x),int),always_reply=np.zeros(len(x),int))
        report["levels"][str(n)] = {
            k:restrict(pred,y[:,1],x[:,0],tasks,set(frozen["keys"][:limit]))
            for k,limit in [("remaining",n),("common",max(LEVELS))]}
    return report


def run(folder, model, binary, archive):
    frozen = json.loads(Path(model).read_bytes())
    record = json.loads((HERE / "adapt_freeze.json").read_bytes())
    if root(frozen) != record["payload"]:
        raise ValueError("target edit changed")
    for name,d in record["code"].items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != d:
            raise ValueError("evaluation code drift")
    out = {}
    for agent in WORKFLOW:
        episodes,digest = read_target(folder,agent,WORKFLOW,"_telecom-workflow_default_")
        out[agent] = dict(archive=digest,**assess(episodes,frozen,binary))
    for d in DOMAINS:
        ids,episodes = read(archive,d,"o4")
        allowed = set(split(ids)[1])
        # Only for retention. Source task keys get the original domain namespace.
        selected = [e for e in episodes if task_root(d,e["task_id"]) in allowed]
        panel = dict(frozen,keys=[])
        out[d] = assess(selected,panel,binary)
        out[d]["task_set"] = root(sorted(allowed))
    return out


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
