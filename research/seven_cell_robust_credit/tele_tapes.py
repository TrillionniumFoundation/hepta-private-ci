"""Create anonymized, delayed, finite simulator observations for the ordinary-service test."""
from itertools import permutations
import json
from pathlib import Path
import sys

from sense_prepare import HERE,check,digest,dump,pin,put
from tele_driver import groups
from tele_fit import bits
from tele_policy import Reader,Ticket
from tele_read import Simulator,disclosed,DETAIL


def prepare(repo,file):
    sim = Simulator(repo)
    populations = {}
    ids = {}
    for phase in ("dev","B","C"):
        tasks,train,seq = groups(repo,phase)
        for label,indices in [(phase,seq)]+([("A",train)] if phase=="dev" else []):
            ids[label] = [i for i in indices if disclosed(tasks[i])[2].startswith("Your phone")]
            rows = []
            for i in ids[label]:
                case = sim.open(tasks[i]["initial_state"])
                sensor = Reader(Ticket(case).invoke,disclosed(tasks[i])[0])
                sensor.all()
                target,extra = bits(tasks[i])
                check(extra==0 and target in (0,12,16),"scope")
                rows.append([sensor.line,sensor.original,sensor.card,case.audit.count(DETAIL),target])
            populations[label] = rows
    check({k:len(v) for k,v in ids.items()}==dict(A=12,dev=15,B=6,C=12),"ordinary-service strata")
    calls = (("A",0),("dev",0),("dev",6),("A",6),("B",0),("C",0),("C",6))
    source = [[ids[k][base+i] for k,base in calls] for i in range(6)]
    check(len(set(sum(source,[])))==42,"disjoint windows")
    trajectories = [[populations[k][base+i] for k,base in calls] for i in range(6)]
    mapping = list(permutations(range(3),2))+[(0,3),(3,0)]
    payload = dump(dict(bundle=trajectories,alternatives=mapping))
    put(file,payload)
    return dict(inputs=pin(payload),ids=pin(dump(source)),cases=42,windows=len(trajectories),
                alternatives=mapping,bytes=len(payload),sources={k:digest(HERE/k)
                for k in ("tele_tapes.py","tele_driver.py","tele_checks.json","tele_C.json","tele_read.py",
                          "tele_policy.py","tele_fit.py","tele_cost.json")})


if __name__=="__main__":
    print(json.dumps(prepare(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
