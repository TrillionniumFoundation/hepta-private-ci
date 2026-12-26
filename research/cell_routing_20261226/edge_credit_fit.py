"""Select the constrained circuit using only the original development split."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from action_edge import NAMES,control,gate_dev,recover
from action_edge_eval import frozen
from dialogue_data import load as panel
from dialogue_fit import inputs
from edge_credit import allow,run_live,streams,summary,sweep,teacher
from method_data import build,sha
from method_stage import sources
from prefix import require

LOCK = ("EDGE_LIMIT_PLAN.md","edge_credit.py","edge_credit_fit.py","edge_limit.hepta","edge_limit.cc",
        "action_edge_eval.py","action_edge.py","action_edge_fit.json","action_edge_eval.json")


def save_streams(folder,split,groups,c):
    folder.mkdir(exist_ok=True)
    result = {}
    for j,ix in enumerate(streams(groups,c)):
        b = c.key[ix].astype(np.uint8).tobytes()
        name = f"{split}_{j}"
        p = folder/name
        if p.exists():
            require(p.read_bytes()==b,"input drift")
        else:
            p.write_bytes(b)
        result[name] = dict(n=len(ix),digest=sha256(b).hexdigest())
    return result


def run(work,root,folder,out,reverse):
    w,heads = recover(work)
    fit = frozen()
    d = build(root,"dev",False)
    gate = gate_dev(panel(folder,"dev",inputs()["dev"]),work)
    c = control(d.base,d.group,d.depth,d.catalog,gate,w,fit["threshold"])
    require(d.identity()==fit["input"] and sha(c.weight)==fit["bucket"] and sha(gate)==fit["gate"],"control")
    active = teacher(d,c,dict(reversed(list(heads.items()))) if reverse else heads)
    cost,quality = sweep(d.group,d.label,c,active)
    result = {}
    for name in NAMES:
        item = summary(cost,quality[name])
        prior = fit["summary"][name]["selected"]["1/3"]["dialogue"]["mask"]
        item["prior"] = dict(mask=prior,perfect=int(quality[name][prior]),reads=int(cost[prior]))
        for mask in {0,65535,item["selected"],prior}:
            u,_ = allow(c,d.group,mask)
            v = run_live(d,c,heads[name],u)
            correct = np.bincount(d.group[v!=d.label],minlength=d.group.max()+1)==0
            require(u.sum()==cost[mask] and correct.sum()==quality[name][mask],"dev enumeration")
        result[name] = item
    return dict(source=sources(LOCK),streams=save_streams(out,"dev",d.group,c),results=result)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v) for v in sys.argv[1:5]),bool(int(sys.argv[5]))),indent=2,sort_keys=True))
