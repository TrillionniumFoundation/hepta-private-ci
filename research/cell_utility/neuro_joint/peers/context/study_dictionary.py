"""Check the compressed slot scheme against the earlier unshared local baseline."""
import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from prefix import root,task_root
from transfer_domain.score import read_target
from ...adaptive.compare import rows,source
from ..groups import TYPES
from .dictionary import LEVELS,codebook,simulate
from .online import play

NAMES = (*LEVELS,"raw","raw_net")


def load_panel(archive,folder):
    seq,_ = source(archive)
    book = codebook(seq)
    streams = {}
    for j,t in enumerate(TYPES):
        episodes,_ = read_target(folder,t)
        for ep in episodes:
            q,y,_ = rows([ep],"telecom",t)
            require(len(q)==1,"projection")
            k = task_root("telecom",ep["task_id"]),4*j+ep["trial"]
            require(k not in streams,"duplicate")
            # No graph required. Duplicate raw in the unused fine comparison of the old study.
            keys = [(4*b[0]+2*b[11]+b[2],bytes(b),bytes(b)) for b in q[0]["features"]]
            streams[k] = keys,np.array(y)
    roster = sorted({t for t,_ in streams})
    order = sorted(range(12),key=lambda k:root(["order-12-v1",k]))
    require(len(roster)==114 and len(streams)==114*12,"roster")
    return [[streams[t,i] for i in order] for t in roster],book,np.array(order)//4


def summary(a,h,n):
    scores = {k:dict(zip(("brier","hit"),a[:,:,j].mean(axis=(0,1)).tolist()))
              for j,k in enumerate(NAMES)}
    idx = np.random.default_rng(241226111).integers(0,len(a),size=(4000,len(a)))
    compare = {}
    for j,key in enumerate(NAMES):
        if j:
            d = (a[:,:,0,0]-a[:,:,j,0]).mean(axis=1)
            compare[key] = dict(diff=float(d.mean()),
                                interval=np.quantile(d[idx].mean(axis=1),[.025,.975]).tolist())
    passed = all(compare[k]["interval"][1]<0 and compare[k]["diff"]<0 for k in
                 ("raw","uniform","raw_net")) and scores["primary"]["hit"]>=scores["raw"]["hit"]
    return dict(scores=scores,primary_minus=compare,rows=int(n.sum()),passes=passed,
                counters=dict(zip(("covered","any_peer","supplied_edges","changed","decisions"),
                                  h.sum(axis=(0,1)).tolist())))


def run(archive,folder):
    tasks,book,types = load_panel(archive,folder)
    ref,_,_,_ = play(tasks)
    a,h,n,stats,_ = simulate(tasks,book)
    require(np.allclose(a[:,:,-1],ref[:,:,3],atol=1e-12,rtol=0),"local baseline")
    require(n.sum()==23897,"rows")
    a = np.concatenate((a,ref[:,:,6:7]),axis=2)
    original = json.loads(Path(__file__).with_name("results.json").read_bytes())
    report = {}
    for j,name in enumerate(TYPES):
        report[name] = {}
        for label,i in (("all",0),("suffix",57)):
            s = summary(a[i:,types==j],h[i:,types==j],n[i:,types==j])
            for method in ("raw","raw_net"):
                for key,v in s["scores"][method].items():
                    require(abs(v-original["panels"][name][label][method][key])<1e-12,
                            "earlier control drift")
            report[name][label] = s
    return dict(conditions=report,cost=stats,passes=all(s["suffix"]["passes"] for s in report.values()))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
