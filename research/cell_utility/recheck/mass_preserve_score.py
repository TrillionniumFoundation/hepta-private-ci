"""Compare the same gated action after fixing the old logits."""
import json
from pathlib import Path
import sys
import numpy as np
from .mass_preserve import make
from .mass_cross_score import group,truth
from .mass_inputs import code,need


def evaluate(root):
    lock = json.loads(Path(__file__).with_name("mass_preserve.json").read_bytes())
    out,acts = make(root)
    need(lock["stamps"]==out["stamps"],"decision pin")
    results = {}
    for j,(name,y,flags) in enumerate(truth(root),1):
        results[name] = {}
        for label,mask in [("all",np.ones_like(y,dtype=bool)),("clean",np.array(list(flags))=="0")]:
            hits = {k:((v[j]==y)&mask).reshape(-1,10) for k,v in acts.items()}
            rows = {k:h.sum(0).tolist() for k,h in hits.items()}
            pairs = {}
            for a,b in (("H","train"),("H","Bfix"),("train","Bfix"),
                        ("H+","train+"),("H+","Bfix+"),("train+","Bfix+")):
                pairs[a+" vs "+b] = group(hits[a],hits[b])
            results[name][label] = dict(rows=rows,pairs=pairs,n=mask.reshape(-1,10).sum(0).tolist())
    return results


if __name__=="__main__":
    print(code(evaluate(sys.argv[1])))
