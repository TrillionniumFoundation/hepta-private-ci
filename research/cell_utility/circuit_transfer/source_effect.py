"""Score immutable-call tool ranking only after the complete model lock matches."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np
from source_effect_fit import bind,t,NAMES,require
from rename_tools import names,score,clean


def average(seq):
    return {k:sum((r[k] for r in seq),F())/len(seq) for k in seq[0]}


def summarize(study,heads,target):
    rows = study.collect(target,2)
    base = t.predict(rows,heads[target+"/any/plain"])[0]
    ref = score(study,rows,base,base)
    def read(id):
        p = np.where(base>0,names(rows,heads[id]),0)
        m = score(study,rows,base,p)
        require(m["flipped"]==0 and m["false_tool"]==ref["false_tool"] and
                m["missed"]==ref["missed"],"gate")
        return {k:v for k,v in m.items() if k!="misnamed"}
    metrics = {}
    for domain,key in (("own",target),("all","all")):
        for kind in ("any","tool"):
            for variant in ("plain","role"):
                suffix = "/"+kind+"/"+variant
                metrics[domain+suffix] = read(key+suffix)
    require(metrics["own/any/plain"]["switched"]==0,"null")
    for control in ("repeated","match","match4"):
        metrics[control] = read(target+"/"+control)
    for i in range(4):
        metrics["mix"+str(i)] = read("mix"+str(i))
    metrics["rotation"] = average([metrics["mix"+str(i)] for i in range(4)])
    metrics["singles"] = average([read(name+"/match") for name in NAMES])
    metrics["joint"] = read("joint")
    return dict(domain=study.domain,target=target,positions=len(rows),scores=metrics)


def compare(rows,base,alt):
    def delta(r,key):
        return r["scores"][alt][key]-r["scores"][base][key]
    out = {}
    for field in ("balanced","tools"):
        gaps = [delta(f,field) for f in rows]
        out[field] = dict(mean=sum(gaps,F())/len(gaps),wins=sum(x>0 for x in gaps),
                          ties=sum(x==0 for x in gaps),minimum=min(gaps),maximum=max(gaps),
                          by_domain={d:sum((delta(f,field) for f in rows if f["domain"]==d),F())/4
                                     for d in t.prefix.DOMAINS})
    return out


def run(folder):
    record,items = bind(folder)
    path = Path(__file__).with_name("source_effect_lock.json")
    require(record==json.loads(path.read_bytes()),"unregistered fit")
    rows = [summarize(study,heads,target) for study,heads in items for target in NAMES]
    require(len(rows)==8 and sum(f["positions"] for f in rows)==3914,"panels")
    summary = {}
    for code in rows[0]["scores"]:
        seq = [r["scores"][code] for r in rows]
        m = average(seq)
        summary[code] = {k:v if k in ("balanced","tools") else v*len(seq) for k,v in m.items()}
    ref = json.loads(Path(__file__).with_name("rename.json").read_bytes())
    for f,r in zip(rows,ref["folds"],strict=True):
        require(f["domain"]==r["domain"] and f["target"]==r["target"],"domain")
        for code,key in (("own/any/plain","before"),("all/tool/role","conditional")):
            same = r["pairs"]["own-all"]["quality"][key]
            require(all(F(v)==F(same[k]) for k,v in f["scores"][code].items()),"reproduction")
    contrasts = {tag:compare(rows,left,right) for tag,left,right in (
        ("before","own/any/plain","all/tool/role"),
        ("local_objective","own/any/plain","own/tool/role"),
        ("full","own/tool/role","all/tool/role"),
        ("repeats","repeated","all/tool/role"),
        ("equal","match","rotation"),
        ("average","singles","rotation"),
        ("more","rotation","joint"),
        ("mass","match4","joint"))}
    overall = all(contrasts[tag][key]["mean"]>0 for tag in ("full","equal")
                  for key in ("balanced","tools"))
    stable = all(x>0 for tag in ("full","equal") for key in ("balanced","tools")
                 for x in contrasts[tag][key]["by_domain"].values())
    return clean(dict(folds=rows,summary=summary,contrasts=contrasts,
                      both=overall,across_domains=stable,production=False))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
