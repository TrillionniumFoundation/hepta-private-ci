"""Run conditional peer priors on the exposed 114-task, 12-stream replay."""
import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from prefix import root,task_root
from transfer_domain.score import read_target
from ...adaptive.compare import rows
from ..groups import TYPES,stream3
from ..online import play as old
from ..study import fit
from .online import ARMS,play,project_keys

NAMES = (*ARMS,"linked")


def attach(folder,teacher,roster,graphs):
    episodes,_ = read_target(folder,teacher)
    keys = {}
    for ep in episodes:
        seq,y,_ = rows([ep],"telecom",teacher)
        require(len(seq)==1,"episode")
        raw = np.asarray(seq[0]["features"])
        i = roster.index(task_root("telecom",ep["task_id"]))
        j = ep["trial"]
        x,truth = graphs[i][j]
        require((i,j) not in keys and np.array_equal(truth,y),"row alignment")
        keys[i,j] = project_keys(raw,x),truth
    return [[keys[i,j] for j in range(4)] for i in range(len(roster))]


def summary(values,factors):
    data = {key:dict(zip(("brier","hit"),values[:,:,j].mean(axis=(0,1)).tolist()))
            for j,key in enumerate(NAMES)}
    rng = np.random.default_rng(241226111)
    idx = rng.integers(0,len(values),size=(4000,len(values)))
    def pair(arm,base):
        diffs = (values[:,:,NAMES.index(arm),0]-values[:,:,NAMES.index(base),0]).mean(axis=1)
        lo,hi = np.quantile(diffs[idx].mean(axis=1),[.025,.975])
        return dict(diff=float(diffs.mean()),interval=[float(lo),float(hi)])
    data["network_minus"] = {key:pair("context",key) for key in NAMES if key!="context"}
    data["other"] = {a+"_minus_"+b:pair(a,b) for a,b in
                     (("raw_net","raw"),("coarse_net","coarse"),("fine","coarse"),
                      ("fine","raw"),("equal","fine"))}
    data["passes"] = (data["context"]["hit"]>=data["fine"]["hit"] and
                      all(data["network_minus"][k]["interval"][1]<0 and
                          data["network_minus"][k]["diff"]<0 for k in
                          ("fine","coarse","raw","equal","raw_net","linked")))
    data["leverage"] = dict(zip(("coefficient","peer_range","actual","new"),
                                 factors.mean(axis=(0,1)).tolist()))
    return data


def run(chain,toolchain,compiler,archive,folder,bin_dir):
    maps,heads,info = fit(chain,toolchain,compiler,archive,bin_dir)
    data = [stream3(folder,t,bin_dir,maps,heads) for t in TYPES]
    require(all(a==data[0][0] for a,_ in data),"different tasks")
    enhanced = [attach(folder,t,*d) for t,d in zip(TYPES,data,strict=True)]
    order = sorted(range(12),key=lambda k:root(["order-12-v1",k]))
    tasks = [[data[j//4][1][i][j%4] for j in order] for i in range(114)]
    keyed = [[enhanced[j//4][i][j%4] for j in order] for i in range(114)]
    n = sum(len(y) for task in keyed for _,y in task)
    require(n==23897,"decisions")
    _,base,_ = old(tasks,8)
    values,leverage,stats,_ = play(keyed)
    values = np.concatenate((values,base[:,:,3:4]),axis=2)
    require(np.isfinite(values).all(),"scores")
    earlier = json.loads((Path(__file__).parents[1]/"group_results.json").read_bytes())
    summary_log = {}
    for t,name in enumerate(TYPES):
        cols = [i for i,k in enumerate(order) if k//4==t]
        row = {label:summary(values[start:,cols],leverage[start:,cols])
               for start,label in [(57,"suffix"),(0,"all")]}
        require(abs(row["suffix"]["linked"]["brier"]-
                    earlier["panels"][name]["linked"]["brier"])<1e-12,"original")
        summary_log[name] = row
    return dict(solver=info,stats=stats,panels=summary_log,n=n,
                passes=all(r["suffix"]["passes"] for r in summary_log.values()))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
