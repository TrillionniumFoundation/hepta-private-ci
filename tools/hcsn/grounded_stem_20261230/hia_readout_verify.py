"""Standard-library aggregate verification; this is not a second VM execution."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE=HERE
if not (BASE/"bind_results.json").is_file():
    from tools.hcsn.grounded_stem_20261230 import __path__ as locations
    BASE=Path(next(path for path in locations if (Path(path)/"bind_results.json").is_file()))


def need(ok,why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def valid(x):
    return type(x) is str and len(x)==64 and len(bytes.fromhex(x))==32


def audit(d,controls):
    origin=d["pins"]
    need(d["schema"]=="hepta.local.hia.readout.v1" and not any(d[k] for k in
         ("trained","new_holdout","device_actions","production")),"scope")
    need(origin==controls["core"] and origin["files"]==
         {k:digest(HERE/k) for k in ("hia_readout.py","hia_readout_eval.py")} and
         controls["code"]==digest(HERE/"hia_readout_controls.py"),"source")
    for k,f in [("plan","bind_plan.json"),("results","bind_results.json"),
                ("readback","massive_readback.json"),("vm","hia-vm-sources.sha256")]:
        need(origin[k]==digest(BASE/f),"source "+k)
    need(origin["plan"]=="882420e1fc62a82c10367d8ac07c7ade86faa0c61fc0a51d61ab375420778f11"
         and origin["results"]=="c1b9a612edad5af9267ca15b2732ab8198eb7ba67979fefd7531ce6ba4e4e36d",
         "fixed archive")
    ref=json.loads((BASE/"bind_results.json").read_bytes())
    need(d["sources"]=={k:x["digest"] for k,x in ref["sources"].items()},"inputs")
    for name in ("main","parent"):
        summary=d["summary"][name]
        need(d["seals"][name]==ref["seals"][name] and
             all(summary["counts"][k]==ref["all"]["scores"][name][k]
                 for k in ("total","per","joint")),"scores "+name)
        need(summary["below"]+summary["low_gap_over_min"]==summary["counts"]["total"]["miss"]
             and valid(summary["stable_argmax"]) and valid(summary["two_values"]),"rates")
    need(all(x["n"]==sum(x["events"])==11514 for x in d["groups"].values())
         and d["main"]["event_counts"]==list(map(sum,zip(*[
             x["events"] for x in d["groups"].values()],strict=True))),"group size")
    need(d["main"]["all_outputs"]==d["main_unique"]["all_outputs"]
         and d["main_unique"]["event_counts"]==d["parent_unique"]["event_counts"],"unique")
    programs={}
    for name in ("main","main_unique","parent_unique"):
        data=d[name]
        count=46056 if name=="main" else 3869
        need(data["evaluated_rows"]==count and data["projected_rows"]==46056-count
             and data["mode"]==("all" if name=="main" else "unique")
             and valid(data["observations"]) and valid(data["all_outputs"]),"work")
        actual=[0]*9
        calls=duration=ticks=0
        for p in data["core_programs"]:
            k,b,n=p["k"],p["b"],p["calls"]
            need(0<=k<=8 and 1<=b<=16 and 0<n and p["scalar_inputs"]==60*k*b
                 and p["scalar_outputs"]==64*b and p["steps"]==n*(2+b*(426+60*k))
                 and p["canonical_bytes"]<=8388608 and valid(p["sha256"]),"program")
            need(programs.setdefault((k,b),p["sha256"])==p["sha256"],"same shape")
            actual[k]+=b*n
            calls+=n
            duration+=p["vm_ns"]
            ticks+=p["steps"]
        need(actual==data["event_counts"] and sum(actual)==count
             and calls==data["calls"]==sum((n+15)//16 for n in actual)
             and ticks==data["ticks"] and 0<duration==data["vm_ns"]<=data["elapsed_ns"],"totals")
    bad=controls["negative_controls"]
    need(len(bad)==len({x["name"] for x in bad})==15 and
         [x["error"] for x in bad]==["ValueError"]*11+["HIAProgramBudgetExceeded"]*2+
         ["HIAProgramRejected"]*2 and controls["successful_calls"]==24 and
         controls["successful_ticks"]==136032 and controls["threshold_cases"]==240 and
         controls["extra_cases"]==24 and controls["device_actions"]==0,"controls")
    need(controls["program"]["scalar_inputs"]==7680 and
         controls["program"]["canonical_bytes"]==731440,"ceiling")
    return dict(rows=46056,unique=3869,calls=d["main"]["calls"],steps=d["main"]["ticks"],
                scores=d["seals"]["main"]["positions"],rejections=len(bad))


def main():
    d,ctl=[json.loads((HERE/f"hia_readout_{k}.json").read_bytes()) for k in ("results","controls")]
    result=audit(d,ctl)
    checks=[("main","ticks"),("parent_unique","projected_rows"),("main","calls"),
            ("main","core_programs",2,"steps"),("summary","main","counts","joint"),
            ("seals","main","positions")]
    for seq in checks:
        edited=deepcopy(d)
        x=edited
        for k in seq[:-1]:
            x=x[k]
        x[seq[-1]]+=1
        try:
            audit(edited,ctl)
        except ValueError:
            continue
        raise AssertionError("unexpected acceptance")
    print(result,"altered summaries rejected",len(checks))


if __name__=="__main__":
    main()
