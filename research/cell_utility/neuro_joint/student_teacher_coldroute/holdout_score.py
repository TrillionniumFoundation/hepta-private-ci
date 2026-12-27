"""After action binding, compare the held-out group outcomes and exact bills."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys

from .adjacent import unit_stats
from .commit import elapsed
from .holdout import SCHEMES,commit,emissions,pins
from .judge import restore
from .routes import CASES,HERE,encode,valid


def assess(case,groups,data,heads,receipt):
    result={}
    def judge(tag,r,on,i,size):
        row=result.setdefault(tag,Counter())
        reward=damage=0
        if on:
            reward,damage=unit_stats(groups[r.group],r.answers)
        alerts=sum(r.answers) if on else 0
        valid((reward+alerts)%5==0)
        hits=(reward+alerts)//5
        row.update(groups=1,damage=damage,harmed=int(damage>0),gross=reward,
                   positive=int(reward>0),hits=hits,errors=alerts-hits)
    trial=commit(data,heads,case,groups,judge=judge)
    valid(trial==receipt)
    _,_,col,rate,den,*_=CASES[case]
    for k,stats in result.items():
        bill=trial["fees"][k]
        valid(stats["groups"]==bill["tests"] and stats["hits"]+stats["errors"]==bill["alerts"])
        charge=bill["reads"] if col==2 else bill["loaded"]+bill["persistent"]
        net=stats["gross"]*den-rate*charge
        stats.update(ticks=net)
        stats["net"]=str(F(net,den))
    return result


def compare(results):
    margins={}
    for key in SCHEMES:
        pos="strict/"+key
        winner=results["7"][pos]
        prior=[results[str(j)][pos] for j in range(1,7)]
        a=winner["gross"]-max([0]+[item["gross"] for item in prior])
        b=winner["ticks"]-max([0]+[item["ticks"] for item in prior])
        margins[key]=dict(difference=a,net_ticks=b,eligible=a>0 and winner["damage"]==0)
    return margins


def audit(repo):
    raw=(HERE/"holdout_actions.json").read_bytes()
    info=json.loads(raw)
    valid(info["files"]==pins())
    results={}
    for case,name,groups,data,arms in emissions(restore(repo)):
        model=info["cases"][case][name]
        results.setdefault(case,{})[name]=assess(case,groups,data,arms,model)
        print(case,name,flush=True)
    return dict(source=sha256(raw).hexdigest(),cases=results,
                margins={case:compare(page) for case,page in results.items()})


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    book=audit(Path(sys.argv[1]))
    for suffix,record in (("",book),("_time",elapsed(start,cpu))):
        with (Path(sys.argv[2])/("holdout_score"+suffix+".json")).open("xb") as f:
            f.write(encode(record))
