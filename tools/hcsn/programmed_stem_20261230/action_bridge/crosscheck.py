"""Compare only common observables. This check does not start Calc or execute native code."""
from pathlib import Path
import json

def require(ok):
    if not ok:raise ValueError("reference disagreement")

def run():
    root=Path(__file__).resolve().parent
    sim=json.loads((root/"SIMULATION.json").read_bytes())
    main=json.loads((root/"RESULTS.json").read_bytes())
    smoke=json.loads((root/"SMOKE.json").read_bytes())
    require(sim["scope"]=="independent_js_reference_only")
    require(sim["simulated_episodes"]==main["count"]==384)
    require(sim["groups"].keys()==main["groups"].keys())
    arms={"q24_js":"hia","integer":"direct","reset":"reset","blind":"blind"}
    checks=0
    for key,g in [("all",sim["totals"]),*sim["groups"].items()]:
        actual=main["totals"] if key=="all" else main["groups"][key]
        for src,dst in arms.items():
            for name,value in g[src].items():
                require(value==actual[dst][name])
                checks+=1
    for scene,status,undos,bought,transfers,ok in smoke["records"]:
        record=main["examples"][scene]
        effect=record["truth"]
        require(record["outcome"]==status and effect["correct"] is ok)
        require(effect["orders"]==bought and effect["transfers"]==transfers)
        require(sum(e[0]=="undo" for e in record["events"])==undos)
    print("matching aggregate fields",checks,"smoke examples",len(smoke["records"]))

if __name__=="__main__":run()
