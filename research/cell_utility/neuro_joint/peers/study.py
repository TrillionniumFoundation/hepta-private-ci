import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from hia_online.joint import native_joint
from hia_online.study_pair import score
from hia_online.study_joint import moments
from prefix import task_root
from transfer_domain.score import read_target
from ..adaptive.compare import rows,source
from ..adaptive.intervene import extract
from ..adaptive.ties import tied_graphs
from .online import ARMS,play,summarize


def variants(episodes,choices,binary):
    views,_ = extract(episodes,choices,binary)
    raw = np.asarray([x for e in episodes for x in e["features"]])
    return {"raw":np.c_[raw,np.ones(len(raw),dtype=np.int64)],**views}


def fit(chain,toolchain,compiler,archive,bin_dir):
    seq,y = source(archive)
    maps,graph = tied_graphs(seq)
    expected = json.loads((Path(__file__).parents[1]/"adaptive/tie_results.json").read_bytes())
    require(graph==expected["topology"],"graph drift")
    views = variants(seq,maps,bin_dir/"ties")
    groups = {k:moments(x,np.eye(2,dtype=np.int64)[y]) for k,x in views.items()}
    groups["pooled"] = groups.pop("raw")
    heads,info = native_joint(chain,toolchain,compiler,groups)
    heads["raw"] = heads.pop("pooled")
    return maps,heads,info


def stream(folder,teacher,bin_dir,maps,heads):
    episodes,_ = read_target(folder,teacher)
    roster = sorted({task_root("telecom",e["task_id"]) for e in episodes})
    require(len(roster)==114 and len(episodes)==456,"stream size")
    seq,y,keys = rows(episodes,"telecom",teacher)
    samples = list(zip(keys,[e["trial"] for e in episodes
                    for _ in range_one(e,teacher)],strict=True))
    views = variants(seq,maps,bin_dir/"ties")
    y = np.asarray(y)
    prior = json.loads((Path(__file__).parents[1]/"adaptive/tie_results.json").read_bytes())
    original = prior["panels"][teacher]["arms"]["refit"]["stats"]
    sign = []
    for name,x in views.items():
        w = heads[name]
        check = score(bin_dir/"replay",x,y,w.T)
        if name!="raw":
            require(all(original[name][k]==v for k,v in check.items()),"wrong head")
        sign.append(np.sign(x@(w[:,1]-w[:,0])))
    calls = (np.array(sign).T+1)/2
    panels = {(k,i):[] for k in roster for i in range(4)}
    for pos,pair in enumerate(samples):
        panels[pair].append(pos)
    return roster,[[(calls[panels[k,i]],y[panels[k,i]]) for i in range(4)] for k in roster]


def range_one(e,teacher):
    return range(len(rows([e],"telecom",teacher)[1]))


def play_all(tasks):
    output = {}
    actual = {}
    for period in (0,1,8):
        info,data,_ = play(tasks,period)
        actual[period] = data
        summary = {key:summarize(data[:,j:j+4]) for key,j in (("o4",0),("gpt",4))}
        q = np.array(info["final"])
        own = np.diag(q)
        same = np.array([q[i,4*(i//4):4*(i//4+1)].sum() for i in range(8)])
        info.update(own=float(own.mean()),same_type_other=float((same-own).mean()),
                    other_type=float(1-same.mean()))
        output[str(period)] = dict(traces=info,sources=summary,passes=all(x["passes"] for x in summary.values()))
    require(all(np.allclose(actual[p][:,:,:2],actual[0][:,:,:2],equal_nan=True) for p in (1,8)),
            "peer-free baseline drift")
    # Separate one-stream numerical replay, with no peer distributions or feedback input.
    for i in range(8):
        cost = np.zeros(12)
        for t,batch in enumerate(tasks):
            x,y = batch[i]
            if not len(y):
                continue
            p = np.exp(-.5*cost)
            f = x@(p/p.sum())
            require(abs(float(((f-y)**2).mean())-actual[0][t,i,ARMS.index("self"),0])<1e-12,
                    "independent local replay")
            cost += ((x-y[:,None])**2).mean(axis=0)
    return output


def run(chain,toolchain,compiler,archive,folder,bin_dir):
    maps,heads,info = fit(chain,toolchain,compiler,archive,bin_dir)
    a,first = stream(folder,"o4",bin_dir,maps,heads)
    b,second = stream(folder,"gpt",bin_dir,maps,heads)
    require(a==b,"order")
    tasks = [u+v for u,v in zip(first,second,strict=True)]
    return dict(conditions=play_all(tasks),solver=info,order=["raw",*maps],
                label_count=sum(len(y) for t in tasks for _,y in t))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
