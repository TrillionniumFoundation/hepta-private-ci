"""Reconcile the mainline policy qualification with both repository snapshots."""
from fractions import Fraction as F
import json
import sys

from .changes1115 import changes, need, HERE
from .support1304 import verify


def menu(base,matched,switched,certificate):
    source = base["1"]
    den,rule,_ = zip(*source["rule"]["by_owner"],strict=True)
    need(len(den)==36 and sum(den)==284 and sum(rule)==203)
    columns = {k:[q[1] for q in r["by_owner"]] for k,r in source.items()}
    for k,c in zip(matched["columns"],zip(*matched["per_owner"],strict=True),strict=True):
        need(columns.setdefault(k,list(c))==list(c))
    delta = {k:[v-b for v,b in zip(row,rule,strict=True)] for k,row in columns.items()}
    need(len(delta)==23 and set(delta)==set(certificate["rows"]))
    index = certificate["witness"]-1
    need(den[index]==8)
    counter = 0
    for k,x in delta.items():
        r = certificate["rows"][k]
        cost = matched["evaluated_if_short"].get(k,0)
        need(cost==r["lower_work"] and x[index]==r["witness_delta"])
        need(sum(x)==r["gain"] and r["losers"]==sum(e<0 for e in x))
        need(sum(x)<=min(5,-5*x[index],F(5*cost,6692)))
        counter += sum(x)>0
    need(sum(delta["singles"])==5 and matched["evaluated_if_short"]["singles"]==6692)
    need(max(-F(v,n) for v,n in zip(delta["singles"],den,strict=True))==F(1,8))
    need(sum(max(v) for v in zip(*delta.values(),strict=True))==certificate["account_oracle"]==24)
    need(switched["observed"]["rule"]["by_owner"]==list(rule))
    need(switched["observed"]["protected"]["by_owner"]==list(rule))
    switches = []
    for s in ("5","13"):
        r = switched["single_signal"][s]
        improvement = [a-b for a,b in zip(r["by_owner"],rule,strict=True)]
        need(min(improvement)==0 and sum(improvement)==r["hits"]-203)
        switches.append([sum(improvement),r["work"],r["queries"],sum(v>0 for v in improvement)])
    best = switched["ceilings"]["any"]
    need(not switched["primary_pass"] and best["mask"]==2**5+2**13 and best["losers"]==0)
    need(best["hits"]==209 and best["cost"]==371 and best["count"]==65536)
    return dict(single_mix_positive=counter,witness=index+1,working_bound="5/6692",
                rate_bound=40,oracle=24,hindsight=switches)


def scores(groups,precision):
    out = {}
    for name in ("direct","bp","reply","ridge"):
        rows = [r[name] for r in groups.values()]
        total = sum(r["total"] for r in rows)
        need(total==3914 and len(rows)==8)
        out[name] = dict(hit=sum(r["correct"] for r in rows),
                         macro_percent=round(100*sum(r["macro"] for r in rows)/8,5))
        if name in ("direct","bp"):
            out[name]["raw"] = sum(r["raw_correct"] for r in rows)
    need(not any(all(r["gates"].values()) for r in groups.values()))
    held = precision["held"]
    need(all(held[k]["rows"]==r["ridge"]["total"] and
             held[k]["correct"]==r["ridge"]["correct"] for k,r in groups.items()))
    out["held"] = dict(rows=sum(v["rows"] for v in held.values()),
                       discrepancies=sum(v["different"] for v in held.values()))
    boundary = sum(precision["boundary"].values(),[])
    out["boundary"] = dict(count=len(boundary),**{
        method:sum(x[method]!=x["expected"] for x in boundary) for method in ("c32","c64","python")})
    return out


def levels(doc):
    samples = list(doc["cases"].values())
    need(len(samples)==16 and sum(s["width"] for s in samples)==doc["columns"]==232)
    need(doc["coefficients"]==16*doc["columns"])
    for scale,r in doc["levels"].items():
        failed = 0
        total_bytes = 0
        failed_models = 0
        for s in samples:
            w = s["witnesses"][scale]
            bad = set(w["failed"])
            need(len(bad)==len(w["failed"]) and bad<=set(range(s["width"])))
            failed += len(bad)
            failed_models += bool(bad)
            total_bytes += w["bytes"]
        need(r==dict(columns=232-failed,models=16-failed_models,bytes=total_bytes))
    return doc["levels"]


def main(hepta,chain):
    refs = json.loads((HERE/"changes1304_refs.json").read_bytes())
    h,data = changes(hepta,refs["hepta"],"94364852")
    c,public = changes(chain,refs["chain"],"")
    def one(k,name):
        table = data if k in h else public
        value, = [v for (key,p),v in table.items() if key==k and p.endswith("/"+name+".json")]
        return value
    def route(name):
        return one("95f4726e",name+"_results")
    return dict(hepta=h,chain=c,risk=verify(one("d41e7663","EXACT_QUALIFICATION")),
                bounds=menu(route("pointer"),route("match"),route("switch"),
                            one("6eca5e6d","frontier")["envelope"]),
                projected=levels(one("a213e3f9","projected_audit")),
                projection=scores(one("2a11f425","projection_score"),one("2a11f425","face_precision")))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True,indent=2))
