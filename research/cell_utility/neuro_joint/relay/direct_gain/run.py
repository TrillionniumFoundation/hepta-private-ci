from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import DOMAINS,root
from stream_owner import require
from ..direct_outcome.run import HERE as BASE,TEACHERS,cohort,delta,lock as prior,tick
from .model import fit
from .score import SEED,DRAWS,panel


HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","run.py","model.py","score.py","test_gain.py",
         "../direct_outcome/source.json","../direct_outcome/training.json","../direct_outcome/results.json")


def lock():
    require(prior()==json.loads((BASE/"source.json").read_bytes()),"source changed")
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def train(archive):
    start = tick()
    source = lock()
    require(source==json.loads((HERE/"source.json").read_bytes()),"code")
    old = json.loads((BASE/"training.json").read_bytes())
    require(old["source"]==prior(),"original fit")
    data,roster = cohort(archive,True)
    require(roster==old["rosters"],"roster")
    ready = tick()
    models,times = {},{}
    for d,s in (DOMAINS,DOMAINS[::-1]):
        for i,t in enumerate(TEACHERS):
            u = TEACHERS[(i+1)%len(TEACHERS)]
            k = d+"_"+t
            models[k],times[k] = fit((data[d][t],data[s][t]),(data[d][u],data[s][u]),old["models"][k])
    clocks = dict(models=times,projection=delta(start,ready),total=delta(start,tick()))
    return dict(models=models,rosters=roster,source=source),clocks


def evaluate(archive,clock):
    start = tick()
    trained,training = train(archive)
    require(trained==json.loads((HERE/"training.json").read_bytes()),"training changed")
    ready = tick()
    data,roster = cohort(archive,False)
    require(roster==trained["rosters"],"rosters")
    previous = json.loads((BASE/"results.json").read_bytes())
    require(previous["training"]==root(json.loads((BASE/"training.json").read_bytes())),"old evaluation")
    projected = tick()
    records = {}
    for d in DOMAINS:
        for i,t in enumerate(TEACHERS):
            u = TEACHERS[(i+1)%len(TEACHERS)]
            k = d+"_"+t
            records[k] = panel(archive,d,t,u,data[d][t],data[d][u],trained["models"][k]["models"],
                               previous["panels"][k])
    end = tick()
    times = dict(training=training,projection=delta(ready,projected),score_and_audit=delta(projected,end),
                 total=delta(start,end))
    Path(clock).write_text(json.dumps(times,sort_keys=True,separators=(",",":")))
    passed = all(v["interval"][0]>0 for p in records.values() for v in p["compared"].values())
    return dict(training=root(trained),panels=records,seed=SEED,draws=DRAWS,success=passed)


if __name__=="__main__":
    if len(sys.argv)==1:
        value = lock()
    elif len(sys.argv)==2:
        value = train(sys.argv[1])[0]
    else:
        value = evaluate(*sys.argv[1:])
    print(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False))
