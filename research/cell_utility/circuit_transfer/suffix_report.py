"""Finite counterfactual estimates on exactly the specified eight fits per method/format."""
from statistics import mean
from suffix import FIT, FORMATS, HERE, tr
import json


def read(method):
    return json.loads((HERE/("suffix_"+method+".json")).read_bytes())


def grid(rows,guard):
    out = {}
    for f in FORMATS:
        v = [x[f+guard] for x in rows.values()]
        out[f] = dict(older=sum(a["language"]["changed"] for a in v),
                      anchor=sum(a["anchor"] for a in v),matched=sum(a["suffix_guard"] for a in v))
        for g in FORMATS:
            t = [a["test"][g] for a in v]
            tr.require(sum(s["rows"] for s in t)==3914,"action coverage")
            p = [a["probe"][g] for a in v]
            tr.require(all(len(r[k])==32 and set(r[k])<=set("10") for r in p
                           for k in ("new","changed")),"bits")
            out[f][g] = dict(**{k:mean(s[k] for s in t) for k in ("macro","tools")},
                             **{k:sum(s[k] for s in t) for k in ("correct","valid")},
                             **{k:sum(r[k].count("1") for r in p) for k in ("changed","new")},
                             before=sum(r["before"] for r in p))
    def interaction(k):
        return sum((1 if f==g else -1)*out[f][g][k] for f in FORMATS for g in FORMATS)/2
    out["interaction"] = {k:interaction(k) for k in ("changed","new","macro","tools","correct","valid")}
    return out


def pairing(rows):
    flips = {}
    for f in FORMATS:
        for label in ("new","changed"):
            a = "".join(v[f]["probe"][f][label] for v in rows.values())
            b = "".join(v[f+"_guard"]["probe"][f][label] for v in rows.values())
            flips[f+"_"+label] = {k:sum(x+y==k for x,y in zip(a,b,strict=True)) for k in ("00","01","10","11")}
    return flips


def report():
    result = {}
    for method in FIT:
        rows = read(method)
        result[method] = dict(original=grid(rows,""),guard=grid(rows,"_guard"),flips=pairing(rows))
    return result


if __name__ == "__main__":
    print(json.dumps(report(),sort_keys=True,indent=2,allow_nan=False))
