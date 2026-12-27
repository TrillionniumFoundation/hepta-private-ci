"""Same authorized slots and fixed assignment budget, three observation windows."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import DOMAINS,root
from ..student_teacher_crossalerts import train as prior
from . import tracking as s,policy as p

h,check = s.h,s.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","ORDINAL.md","tracking.py","policy.py","train.py","test_track.py")


def lessons(repo):
    original = json.loads((prior.HOME/"models.json").read_bytes())
    frozen = {path:sha256((HERE/path).read_bytes()).hexdigest() for path in FILES}
    data,inventory,sorted_slots = {},{},{}
    for d in DOMAINS:
        jobs,meter = s.replay(repo,d,True,lambda state:None)
        inventory[d] = meter
        indexes = []
        for key,name,sessions in jobs:
            slot = root(["post-tool-matched-1",d,*key])
            check(slot not in data)
            data[slot] = sessions
            for i in range(min(map(len,sessions))):
                indexes.append((i,slot,name,None))
        sorted_slots[d] = sorted(indexes)
    air = sorted_slots["airline"][:24]
    exact = prior.align(air,sorted_slots["retail"])
    panels = {"airline-00":air,**{"retail-%02d"%i:rows for i,rows in enumerate(exact)}}
    return data,panels,dict(inventory=inventory,files=frozen,prior=root(original)),original


def run(repo):
    tick = h.now()
    data,panels,out,old = lessons(repo)
    before = h.now()
    models = {}
    summary = {}
    for name,labels in panels.items():
        models[name] = {}
        summary[name] = {}
        for window in p.WINDOWS:
            batch = p.select(data,labels,window)
            series = {}
            for key in p.CHOICES:
                picked = [events[int(key[i%3])] for i,events in enumerate(batch)]
                series[key] = p.head(picked)
            if window=="front":
                first = prior.p.rebuild(old["tables"][name])
                check(all(series[k][0]==first[k] for k in p.CHOICES))
            models[name][window] = series
            tags = {}
            for key,values in series.items():
                raw,cuts = p.encode(values)
                tags[key] = [sha256(raw).hexdigest(),sum(values[0][2::3]),*cuts]
            summary[name][window] = tags
    out["index"] = summary
    out["fields"] = ["sha256","operation_or_handoff","C","through_H","through_R"]
    return out,models,dict(total=h.elapsed(tick),fit=h.elapsed(before))


if __name__=="__main__":
    check(len(sys.argv)==3)
    data,_,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,indent=2))
