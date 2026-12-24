"""Exposure diagnostic only. Actions remain disallowed without external confirmation."""
from collections import Counter
import json
from pathlib import Path
import sys
import numpy as np

from hia_online.check import require
from ..chain import execute
from ..intent import HERE,label,read
from .controls import train


def neutral(n,target,eligible,b):
    require(0<=eligible<=target<=n and 0<=b<=min(n-target,eligible),"budget")
    return dict(errors_at_most=b,prompts=n,completed_min=2*(target-b),granted_min=eligible-b,
                wrong_selected_max=b,wrong_cancel_max=b,completed_max=2*target,granted_max=eligible)


def run(csv,repo,work,binary):
    dev,ev,stats = read(csv)
    texts = [s for s,_ in ev]
    truth = np.array([label(k) for _,k in ev])
    arms,probes,evidence = train(dev,texts)
    arms["oracle"] = truth
    result = execute(texts,truth,arms,repo,work,binary)
    prior = json.loads((HERE/"sparse/results.json").read_bytes())
    require(prior["split"]==stats and result["arms"]["baseline"]==prior["arms"]["primary"] and
            result["arms"]["oracle"]==prior["arms"]["oracle"],"original control")
    for name,p in arms.items():
        if name=="oracle":
            continue
        r = result["arms"][name]
        r["wrong_address"] = int(((p==2)&(truth!=2)).sum())
        r["by_negative_intent"] = {str(i):dict(Counter(k for (_,k),g,t in zip(ev,p,truth,strict=True)
                                           if g==i and t!=i)) for i in (1,2)}
        r["lost_correct"] = int(((arms["baseline"]==truth)&(truth!=3)&(p==3)).sum())
        r["combined"] = r["joint_pass"] and not probes[name]["denied_changes"]
    result.update(calibration=evidence,probes=probes,
                  neutral=[neutral(len(ev),result["targets"],result["arms"]["oracle"]["granted"],b)
                           for b in range(33)])
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
