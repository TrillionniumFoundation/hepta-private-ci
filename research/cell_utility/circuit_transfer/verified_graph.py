"""Reconcile aggregate metrics before any outcome is accepted for the corrected panel."""
import json
import sys
from fractions import Fraction as F
from hashlib import sha256,sha1
from pathlib import Path
import yaml

from diversity_data import HERE, PAIR, inspect, load, require
from diversity_eval import run
from diversity_graph import splits, plan

ELIGIBLE = {"verified":tuple(x for x in range(40) if x not in (1,2,39)),
            "multilingual":tuple(range(41,52))+(53,)}
ROSTER = {k:tuple(s for s in a if s not in (39,47)) for k,a in PAIR.items()}


def split(panels):
    return splits(panels,ROSTER)


def validate(root):
    metrics = json.loads((HERE/"diversity_sources.json").read_bytes())["items"]
    meta = json.loads((HERE/"diversity_metadata.json").read_bytes())
    scope,panels = inspect(root)
    out = []
    allowed = {k:[] for k in panels}
    for i,(v,m) in enumerate(zip(metrics,meta,strict=True)):
        require(m["i"]==i and m["path"]==v["path"].replace("per_instance_details.json","metadata.yaml"),
                "bound metadata")
        raw = (Path(root)/m["path"]).read_bytes()
        require(sha256(raw).hexdigest()==m["sha256"] and len(raw)==m["bytes"] and
                sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==m["git_blob"],"digest")
        info = yaml.safe_load(raw)["info"]
        d = load(root,v)
        resolved = sum(x["resolved"] for x in d.values())
        calls = sum(x["api_calls"] for x in d.values())
        reported = F(str(info["resolved"]))
        avg = F(str(info["instance_calls"]))
        n = len(d)
        domain = v["path"].split("/")[1]
        complete = i in scope[domain]["used"]
        ok = complete and abs(F(100*resolved,n)-reported)<=F(1,20) and abs(F(calls,n)-avg)<=F(1,2000)
        out.append(dict(id=i,rows=n,complete=complete,resolved=resolved,
                        declared_percent=str(reported),calls=calls,declared_mean_calls=str(avg),accepted=ok))
        if ok:
            allowed[domain].append(i)
    require({k:tuple(a) for k,a in allowed.items()}==ELIGIBLE,"panel drift")
    return out,{k:v.subset(allowed[k]) for k,v in panels.items()}


def emit(root,mode):
    audit,panels = validate(root)
    if mode=="audit":
        return audit
    if mode=="lock":
        return plan(panels,split)
    require(mode=="score","mode")
    locked = json.loads((HERE/"verified_lock.json").read_bytes())
    out = run(panels,locked,split)
    for key,rows in out.items():
        (HERE/("verified_"+key+".json")).write_text(
            json.dumps(rows,default=str,sort_keys=True,separators=(",",":"))+"\n")
    return {k:r["total"] for k,r in out.items()}


if __name__=="__main__":
    print(json.dumps(emit(*sys.argv[1:]),separators=(",",":"),default=str,sort_keys=True))
