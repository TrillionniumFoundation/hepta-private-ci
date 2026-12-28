"""Replay exposed schedules after removing user-side tool traffic."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np

from prefix import root
from .base_rates import diagnostic, summarize
from .freeze import matrix
from .plastic import replay
from .recall import compare
from .score import extract, read_target, readout
from .switch import FILES, block, panel, audit_paths
from .visibility import agent_view, visible_fit


def trace(folder,agent,fit,binary):
    exclude = set(fit["keys"][:16])
    parts = []
    controls, losses, lengths = [],[],[]
    audit = {}
    for key,d in FILES.items():
        original,_ = read_target(folder,agent,d,"_telecom-workflow_"+key+"_")
        episodes = agent_view(original)
        rows, names, _ = extract(episodes)
        old, keys, _ = extract(original)
        if keys!=names or [v for _,v in rows]!=[v for _,v in old]:
            raise ValueError("different assistant outcomes")
        z = block(episodes,fit,binary)
        losses.append(z[0])
        lengths.append(z[1])
        controls.append(summarize(episodes,fit,binary))
        x,y = matrix(rows)
        ids = np.asarray(names)
        parts.append([(x[ids==k],y[ids==k,1]) for k in sorted(set(names)-exclude)])
        audit[key] = dict(total=len(rows),evaluated=int(z[1].sum()),
                          changed=sum(a!=b for a,b in zip(rows,old,strict=True)))
    return parts,audit,np.concatenate(losses),np.concatenate(lengths),diagnostic(
        *(np.concatenate(p) for p in zip(*controls,strict=True)))


def run(folder,source,binary):
    fit = visible_fit(folder,json.loads(Path(source).read_bytes()))
    result = {"model":root(fit)}
    for agent in ("o4","gpt"):
        parts,audit,loss,steps,controls = trace(folder,agent,fit,binary)
        gate = panel(loss)
        if abs(gate["expected"]-controls["methods"]["six"]["task"]["primary"])>1e-12:
            raise ValueError("six-policy baseline")
        check = {}
        op = parts[0]
        ret = [op[:49],parts[1],op[49:]]
        flat = sum(parts,[])
        shuffled = [flat[i] for i in np.random.default_rng(24122605).permutation(len(flat))]
        info = dict(inputs=audit,gate=gate,partial=audit_paths(loss,steps,.25),
                    simple={k:{m:t["primary"] for m,t in v.items()} for k,v in controls["methods"].items()})
        for name,s in (("regular",parts),("return",ret),("shuffle",[shuffled])):
            r = {}
            if name!="shuffle":
                trees = {}
                for k in ("single","role","tree","balanced_single","balanced_tree"):
                    m = replay(s,k,check)
                    trees[k] = dict(overall=m["overall"],last=m["segments"][-1],leaves=m["leaves"])
                r["trees"] = trees
            r["queues"] = {f"{k}_{alpha}":compare(s,k,alpha,check) for k in
                           ("fifo16","fifo32","majority","parity") for alpha in (0,.5,1)}
            info[name] = r
        def verify(pair):
            w,inputs = pair
            x = np.unique(np.concatenate(inputs),axis=0)
            readout(binary,[w],x)
            return len(x)
        with ThreadPoolExecutor(max_workers=4) as pool:
            info["native"] = dict(heads=len(check),pairs=sum(pool.map(verify,check.values())))
        result[agent] = info
    return result


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
