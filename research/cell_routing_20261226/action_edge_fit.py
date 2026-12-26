"""Select temporal edges without loading any test tapes."""
import json
from pathlib import Path
import sys

import numpy as np

from action_edge import recover,cuts,gate_dev,control,families,info
from dialogue_data import load as panel
from dialogue_fit import inputs
from method_data import build,NONE,sha
from method_stage import load,sources
from prefix import require

LOCK = ("EDGE_PLAN.md","action_edge_fit.py","action_edge.py","method_eval.py","choice_eval.py",
        "federated_eval.py","fedref.json","method_data.py","method_model.py","lexical_eval.py")


def fit(work,root,staged,folder,reverse):
    w,heads = recover(work)
    threshold = cuts(load(root,staged,"train").base,w)
    dev = build(root,"dev",False)
    panel_data = panel(folder,"dev",inputs()["dev"])
    require(np.array_equal(dev.label!=NONE,panel_data.y) and np.array_equal(dev.group,panel_data.group),
            "alignment")
    gate = gate_dev(panel_data,work)
    c = control(dev.base,dev.group,dev.depth,dev.catalog,gate,w,threshold)
    summaries = {key:info(f) for key,f in families(dev,c,heads,reverse)}
    return dict(code=sources(LOCK),threshold=threshold,summary=summaries,input=dev.identity(),
                gate=sha(gate),bucket=sha(c.weight))


if __name__=="__main__":
    print(json.dumps(fit(*(Path(v) for v in sys.argv[1:5]),bool(int(sys.argv[5]))),indent=2,sort_keys=True))
