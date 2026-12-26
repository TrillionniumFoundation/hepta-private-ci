from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import DOMAINS,read,root,split,task_root
from stream_owner import require
from ..direct_gain.model import PRIMARY,decisions,forecasts
from ..direct_gain.run import HERE as BASE,TEACHERS,cohort,delta,lock as earlier,tick
from ..direct_gain.score import first_text
from .bounds import task,summarize,source_covariance


POLICIES = ("mix","mix16_risk","constant")
PROFILES = ("free","bits","text")
HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","bounds.py","run.py","test_bounds.py","../direct_gain/source.json",
         "../direct_gain/training.json","../direct_gain/results.json")


def lock():
    require(earlier()==json.loads((BASE/"source.json").read_bytes()),"prior lock")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def inventory(archive,domain,teacher):
    tasks,episodes = read(archive,domain,teacher)
    wanted = set(split(tasks)[1])
    return {(key,e["trial"]):e for e in episodes if (key:=task_root(domain,e["task_id"])) in wanted}


def group(values,index):
    bits = [r["bits"] for r in values]
    names = [first_text(index[r["task"],r["trial"]],r["bits"],approved=True) for r in values]
    return dict(free=[0]*4,bits=bits,text=names)


def panel(archive,d,t,u,first,other,params,prior):
    chosen = decisions(forecasts(first,params),params,PRIMARY)
    src,dst = inventory(archive,d,t),inventory(archive,d,u)
    require(src.keys()==dst.keys(),"task alignment")
    collected = {k:{m:[] for m in PROFILES} for k in POLICIES}
    corrections = {k:0 for k in POLICIES}
    for i in range(0,len(first),4):
        one,two = first[i:i+4],other[i:i+4]
        require(all(a["task"]==b["task"]==one[0]["task"] and a["trial"]==b["trial"]==j
                    for j,(a,b) in enumerate(zip(one,two,strict=True))),"pair order")
        left,right = group(one,src),group(two,dst)
        y,z = [r["success"] for r in one],[r["success"] for r in two]
        for key,modes in collected.items():
            gate = chosen[key][i//4].tolist()
            corrections[key] += source_covariance(gate,y)
            for mode,events in modes.items():
                events.append(task(left[mode],right[mode],gate,y,z))
    result = {}
    for name,modes in collected.items():
        summaries = {mode:summarize(events) for mode,events in modes.items()}
        free = summaries["free"]
        require(free["switches"]==prior["same"][name]["count"] and free["all_four"]==len(first)//4,
                "prior decisions")
        for key,mode in (("observed","same"),("shift","shift")):
            actual = sum(x[key] for x in modes["free"])/(10*len(first))
            require(abs(actual-prior[mode][name]["net_gain"])<1.e-13,"prior score")
            free[key] = actual
        free["source_covariance"] = float(corrections[name]/len(modes["free"]))
        if free["switches"]:
            c = free["conditional"]
            require(c["assignments"]==24**(len(first)//4),"permutations")
            require(abs(free["observed"]-c["mean"]-free["source_covariance"]-prior["same"][name]["delta_within"])<1.e-13,
                    "conditional mean")
        require(summaries["text"]["maximum"]["matched"]<=summaries["bits"]["maximum"]["matched"],
                "prompt relation")
        result[name] = summaries
    return result


def run(archive,clock):
    start = tick()
    source = lock()
    require(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    trained = json.loads((BASE/"training.json").read_bytes())
    original = json.loads((BASE/"results.json").read_bytes())
    require(root(trained)==original["training"] and trained["source"]==earlier(),"model lock")
    records,roster = cohort(archive,False)
    require(roster==trained["rosters"],"split")
    ready = tick()
    outcomes,timing = {},{}
    for d in DOMAINS:
        for j,t in enumerate(TEACHERS):
            u = TEACHERS[(j+1)%len(TEACHERS)]
            k = d+"_"+t
            previous = original["panels"][k]
            require(previous["other"]==u,"teacher")
            step = tick()
            x = outcomes[k] = panel(archive,d,t,u,records[d][t],records[d][u],
                                    trained["models"][k]["models"],previous["outcomes"]["10"])
            require(x["mix"]["text"]["fixed"]["matched"]==
                    previous["prompts"]["same"]["identical"]["switches"],"matching")
            timing[k] = delta(step,tick())
    clocks = dict(total=delta(start,tick()),load=delta(start,ready),panels=timing)
    Path(clock).write_text(json.dumps(clocks,sort_keys=True,indent=1))
    robust = all(p["mix"]["free"]["maximum"]["low_units"]>0 for p in outcomes.values())
    return dict(source=source,panels=outcomes,robust=robust)


if __name__=="__main__":
    obj = lock() if len(sys.argv)==1 else run(*sys.argv[1:])
    print(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False))
