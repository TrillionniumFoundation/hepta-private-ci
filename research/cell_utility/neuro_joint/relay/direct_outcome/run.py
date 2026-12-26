from hashlib import sha256
import json
from pathlib import Path
import sys


from prefix import DOMAINS,read,root,split,task_root
from stream_owner import require
from ..direct_moments.replay import delta,tick
from .fit import DESIGNS,DIM,centered,exact,examples,exposure
from .score import DRAWS,SEED,panel


HERE = Path(__file__).resolve().parent
TEACHERS = ("gpt","claude","o4")
FILES = ("PLAN.md","PROOF.md","fit.py","score.py","run.py","test_fit.py","test_score.py",
         "../../../prefix.py","../../../inputs.json","../../../stream_owner.py","../direct_moments/replay.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def cohort(archive,training):
    data,info = {},{}
    for d in DOMAINS:
        panels = {}
        roster = None
        for t in TEACHERS:
            tasks,episodes = read(archive,d,t)
            if roster is None:
                roster = tasks
            require(roster==tasks,"different teacher tasks")
            train,held = split(tasks)
            require(not set(train)&set(held) and len(train)>=16,"split")
            keys = train[:16] if training else held
            index = {(task_root(d,e["task_id"]),e["trial"]):e for e in episodes}
            rows = []
            for key in keys:
                for trial in range(4):
                    ep = index[key,trial]
                    bits,before = exposure(ep["messages"])
                    # Offline labels and costs are not arguments to the feature projection.
                    reward = int(ep["reward_info"]["reward"]==1)
                    rows.append(dict(task=key,trial=trial,bits=bits,before=before,
                                     turns=sum(m["role"]=="assistant" for m in ep["messages"]),
                                     success=bytes([reward])[0]))
            panels[t] = rows
        data[d] = panels
        info[d] = dict(training=root(train[:16]),held=root(held),train_tasks=16,
                       held_tasks=len(held),overlap=0)
    return data,info


def fit(arms):
    models,known,times = {},{},{}
    for name,parts in DESIGNS.items():
        start = tick()
        known[name] = {r["bits"] for i,offset,n in parts for r in arms[i][4*offset:4*(offset+n)]}
        models[name],times[name] = {},{}
        for moved,key in ((False,"fitted"),(True,"moved")):
            begin = tick()
            x,y = examples(name,arms,moved)
            ready = tick()
            weights = centered(x,y)
            done = tick()
            nums,denom = exact(x,y)
            require(max(abs(a-b/denom) for a,b in zip(weights,nums,strict=True))<1e-10,"normal equation")
            models[name][key] = [nums,denom]
            times[name][key] = dict(prepare=delta(begin,ready),centered=delta(ready,done),
                                    exact_audit=delta(done,tick()))
        models[name].update(constant=[[0]*DIM+[int(y.sum())],len(y)],n=len(y),success=int(y.sum()),
                            masks=len(known[name]),empty=int((x.sum(axis=1)==0).sum()),
                            mask_bytes=3*len(y),label_bytes=len(y))
        times[name]["total"] = delta(start,tick())
    return models,known,times


def train(archive):
    start = tick()
    source = lock()
    require(source==json.loads((HERE/"source.json").read_bytes()),"code")
    data,info = cohort(archive,True)
    ready = tick()
    fitted,times,known = {},{},{}
    for d,s in (DOMAINS,DOMAINS[::-1]):
        for t in TEACHERS:
            key = d+"_"+t
            fitted[key],known[key],times[key] = fit((data[d][t],data[s][t]))
    clocks = dict(fits=times,projection=delta(start,ready),total=delta(start,tick()))
    return dict(source=source,rosters=info,models=fitted),known,clocks


def evaluate(archive,clock):
    start = tick()
    fitted,known,training = train(archive)
    require(fitted==json.loads((HERE/"training.json").read_bytes()),"training lock")
    ready = tick()
    data,info = cohort(archive,False)
    require(info==fitted["rosters"],"roster mismatch")
    projected = tick()
    records = {}
    for d in DOMAINS:
        for j,t in enumerate(TEACHERS):
            key = d+"_"+t
            other = TEACHERS[(j+1)%len(TEACHERS)]
            records[key] = dict(panel(data[d][t],data[d][other],fitted["models"][key],known[key]),
                                other=other)
    end = tick()
    clocks = dict(training=training,evaluation_projection=delta(ready,projected),
                  scoring=delta(projected,end),total=delta(start,end))
    Path(clock).write_text(json.dumps(clocks,sort_keys=True,separators=(",",":")))
    ok = all(c["interval"][1]<0 for p in records.values() for c in p["contrasts"].values())
    return dict(training=root(fitted),panels=records,success=ok,draws=DRAWS,seed=SEED)


if __name__=="__main__":
    if len(sys.argv)==1:
        result = lock()
    elif len(sys.argv)==2:
        result = train(sys.argv[1])[0]
    else:
        result = evaluate(*sys.argv[1:])
    print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False))
