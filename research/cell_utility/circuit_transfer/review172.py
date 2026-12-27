"""Cross-check pinned distribution, task, action, transfer and observation readbacks."""
from statistics import median
from math import isclose
from pathlib import Path
import json
import sys
from scan_steps import material,check


def distribution(m):
    s = m["cell_routing_20261226/desk_shift_summary.json"]
    r = m["cell_routing_20261226/desk_shift_primary.json"]
    t = m["cell_routing_20261226/desk_fosd_time.json"]
    indices,rows = r["indices"],r["rows"]
    check(len(set(indices))==len(indices)==22 and len(s["expressions"])==12)
    prim = s["primary"]
    check(22*21==len(rows)==prim["pairs"])
    for a,b,g,v,w,z,last in rows:
        check(a+b<=4608 and z==min(v,w) and ((g>0)==(w>=0)))
    for k,*ns in prim["budget"]:
        check(ns==[sum(z[c]>=k for z in rows) for c in (3,4,5)])
    check(sum(z[6]==4095 for z in rows)==prim["strict_all"])
    check(sum(z[6]!=0 for z in rows)==prim["strict_any"])
    check(sum(z[2]>0 and z[3]<0 for z in rows)==prim["positive_but_not_dominant"])
    times = {}
    for k,group in t["samples"].items():
        values = []
        for method in ("c","hia","python"):
            x = group["batches_ns"][method]
            check(len(x)==9 and min(x)>0)
            ns = median(x)/t["reps"]
            check(isclose(ns,group["median_ns"][method]))
            values.append(ns)
        times[k] = values
    return dict(budget=prim["budget"],median_ns=times,without_protection=prim["positive_but_not_dominant"])


def changes(m):
    c = m["recheck/desk_cross_score.json"]
    check(not c["executed_sdk"] and not c["settlement"])
    values = {}
    for name,part in c["panels"].items():
        data = part["results"]
        for key,v in data.items():
            check(v["hits"]==sum(v["group"]) and v["hits"]*100-v["calls"]==v["net"])
            for base,(new,old) in v["delta"].items():
                check(v["hits"]-data[base]["hits"]==new-old)
        values[name] = [[data[k][v] for v in ("hits","calls","net")] for k in ("set-70","set-77")]
    return values


def growth(m):
    r = m["seven_cell_robust_credit/grow_report.json"]
    check(len(r["blocks"])==6 and len(r["steps"])==4)
    for k in ("A16","X"):
        v = [b["sums"][k] for b in r["blocks"]]
        check(list(map(sum,zip(*v[:5],strict=True)))==r["main"][k])
        check(list(map(sum,zip(*v[1:5],strict=True)))==r["following"][k])
    a,b = r["main"]["A16"],r["main"]["X"]
    check(not any(r["passes"].values()) and not any(x["passed"] for x in r["steps"]))
    return dict(gain=a[0]-b[0],saved=b[1]-a[1],original=b,ranked=a,pass_count=0)


def edits(m):
    g = m["contrast_gpu/result.json"]
    check(not g["activated"] and not g["private_input"] and g["worlds"]==128)
    training,values = {},{}
    for key,r in g["fits"].items():
        w = r["weights"]
        check(w["direct"]["sha"]==w["bp64"]["sha"]==w["bp512"]["sha"])
        training[key] = [median(r["direct_s"]),r["backprop_s"]["bp64"],r["backprop_s"]["bp512"]]
    for key,r in g["results"].items():
        v = r["rows"]
        check(v["direct"]==v["bp64"]==v["bp512"])
        values[key] = v["direct"]["ce"][0]
    check(values["stable"]<0<min(values["vanish"],values["reverse"]))
    return dict(training=training,ce=values)


def reads(m):
    r = m["cell-routing-20261226/desk_reads.json"]
    b = m["cell-routing-20261226/desk_bound.json"]
    check(len(r["per_first"])==13)
    costs = [0]
    for _ in range(48):
        # Every initial state has twelve possible completions.
        more = [10**9]*(len(costs)+12)
        for i,old in enumerate(costs):
            for j,option in enumerate(r["per_first"]):
                more[i+j] = min(more[i+j],old+option[0])
        costs = more
    check(costs==r["total"])
    for mode,rows in b["curves"].items():
        check([z["wins"] for z in rows]==r["cap_max"])
        for z in rows:
            check(z["net"]==100*z["wins"]-z["calls"])
            check(sum(c for n,c in z["histogram"])==576 and sum(n*c for n,c in z["histogram"])==z["reads"])
    i = r["names"].index(["rank","7","learnt"])
    z = r["results"]["novel"][i]
    check(z[0]==300 and costs[300]<=z[1][0]<=z[2][0])
    return dict(maximum=r["cap_max"],any=costs[300],same=z[1][0],actions=z[2][0])


def review(m):
    return {fun.__name__:fun(m) for fun in (distribution,changes,growth,edits,reads)}


if __name__=="__main__":
    print(json.dumps(review(material(Path(sys.argv[1]),"172")),sort_keys=True,separators=(",",":")))
