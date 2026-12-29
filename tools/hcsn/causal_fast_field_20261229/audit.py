"""Check pinned manifests and reported measurements without recomputing the heavy runs."""
import json
import hashlib
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
STEM = HERE.parent/"causal_stem_20261229"
METHODS = ("cos","table")
PATHS = ("dense",)+METHODS


def data(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def check(value):
    if not value:
        raise ArithmeticError("inconsistent release")


def audit():
    bench = data("BENCHMARK")
    ops = data("OPERATORS")
    edge = data("EDGE")
    costs = data("TIMING")["times"]
    summary = {m:dict(changed=0,count=0,state_peak=0,output_peak=0.,flips=[0,0],
                      compared=[0,0],act=0,edge_flips=[0,0],edge_trials=[0,0]) for m in METHODS}
    check(hashlib.sha256((STEM/"q24_renewal.hepta").read_bytes()).hexdigest()==bench["source"])
    for tag,r,o,g in zip(("0.1B","0.5B","1B"),bench["records"],ops,edge,strict=True):
        check(r["size"]==o["size"]==g["size"]==tag)
        root = STEM/"results"/tag
        manifest = json.loads((root/"manifest.json").read_bytes())
        check(hashlib.sha256((root/"weights.npz").read_bytes()).hexdigest()==r["packed_sha256"])
        check(manifest["weights"]==r["scalars"] and len(manifest["tensors"])==r["tensors"]
              and manifest["sha256"]==r["expanded_sha256"])
        d,layers = r["width"],r["layers"]
        check(o["positions_checked"]==layers*4 and o["indexed_positions"]==r["indexed_positions"])
        check(o["edited"]["rejected_analytic"] and o["edited"]["changed"]>0)
        for ref in (o["table"],o["edited"]["table"]):
            for mode in ("C","Ct"):
                record = ref[mode]
                check(record["peak"]<1e-12 and record["entries"]==d*d and record["round_differences"]==0)
        for key,shape in (("short",[1,8,32]),("long",[2,96,32])):
            b,t,_ = shape
            x = r[key]
            check(x["shape"]==shape)
            for method in METHODS:
                u = x[method]
                trace = u["trace"]
                check(trace["pairs"]==layers*d*b*t and u["output_count"]==28*b*t)
                check(trace["first"] is not None and min(trace["changed_ba"])>0 and u["output_changed"]>0)
                check(u["output_sha256"]==x["outputs"][method][2])
                check(max(u["per_head_peak"])==u["output_peak"] and len(u["per_head_peak"])==7)
                check(u["act_count"]==b*t and u["act_flips"]==u["sign_flips"]==0)
                s = summary[method]
                s["changed"] += u["output_changed"]
                s["count"] += u["output_count"]
                s["state_peak"] = max(s["state_peak"],*trace["peak_ticks_ba"])
                s["output_peak"] = max(s["output_peak"],u["output_peak"])
                s["act"] += u["act_count"]
                for j,rule in enumerate(u["pred_thresholds"]):
                    check(rule["compared"]==4*b*t and rule["flips"]==0)
                    s["flips"][j] += rule["flips"]
                    s["compared"][j] += rule["compared"]
            trials = costs[tag][key]
            check(all(len(trials[k])==3 for k in PATHS))
            medians = [median(c["cpu"] for c in trials[k]) for k in PATHS]
            print(tag,key,"s",*[round(x,6) for x in medians],
                  "ms/event",*[round(1000*x/(b*t),3) for x in medians])
        for method in METHODS:
            for j,rule in enumerate(g["modes"][method]["last"]):
                s = summary[method]
                check(rule["bracketed"]==12)
                s["edge_flips"][j] += rule["flips"]
                s["edge_trials"][j] += rule["bracketed"]
                if rule["flips"]:
                    ex = rule["example"]
                    check((ex["dense"]<rule["cut"])!=(ex["candidate"]<rule["cut"]))
    for method,s in summary.items():
        check(s["edge_trials"]==[36,36] and min(s["edge_flips"])>0)
        print(method,s)


def followup(method,arrays,clock):
    records = data(arrays)
    times = data(clock)
    peak=0.
    ticks=changes=0
    flips=[0,0]
    for r,base,edge in zip(records,data("BENCHMARK")["records"],data("EDGE"),strict=True):
        tag = base["size"]
        d = base["width"]
        check(r["size"]==tag and r["expanded_sha256"]==base["expanded_sha256"])
        check(r["edited"]["rejected_asymmetric"] and r["edited"]["changed"]>0)
        check(r["edge"]["inputs"]==edge["inputs"])
        for t in (r["table"],r["edited"]["table"]):
            check(all(row["entries"]==d*d and row["round_differences"]==0 and row["peak"]<1e-12
                      for row in t.values()) and len(t)==2)
        if method=="tiles":
            b = r["base_width"]
            check(b*(1<<r["depth"])==d and r["entries"]==(d*d+2*b*b)//3)
        for i,e in enumerate(r["edge"]["last"]):
            check(e["trials"]==12)
            flips[i] += e["flips"]
            if e["flips"]:
                ex = e["example"]
                check((ex["dense"]<e["cut"])!=(ex["candidate"]<e["cut"]))
        for k in ("short","long"):
            row = r[k]
            ref = base[k]
            check(row["inputs"]==ref["inputs"] and row["outputs"]["dense"]==ref["outputs"]["dense"])
            check(row["output_sha256"]==row["outputs"][method][2] and row["output_count"]==ref["cos"]["output_count"])
            check(row["trace"]["pairs"]==ref["cos"]["trace"]["pairs"])
            check(max(row["per_head_peak"])==row["output_peak"] and len(row["per_head_peak"])==7)
            check(row["sign_flips"]==row["act_flips"]==0 and all(z["flips"]==0 for z in row["pred_thresholds"]))
            peak=max(peak,row["output_peak"])
            ticks=max(ticks,*row["trace"]["peak_ticks_ba"])
            changes+=row["output_changed"]
            trials = times[tag][k]
            check(all(len(trials[name])==3 for name in ("dense",method)))
            medians = [median(m["cpu"] for m in trials[name]) for name in ("dense",method)]
            print(tag,k,method,"s",*[round(x,6) for x in medians],
                  "ms/event",*[round(x*1000/row["act_count"],3) for x in medians])
    check(peak>0 and ticks>0 and changes>0 and sum(flips)>0)
    print(method,dict(output_peak=peak,state_peak=ticks,changed=changes,edge_flips=flips))


if __name__=="__main__":
    audit()
    followup("folded","FOLDED","FOLD_TIMING")
    followup("tiles","TILES","TILE_TIMING")
