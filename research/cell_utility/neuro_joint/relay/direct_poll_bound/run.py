from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check
from ..direct_queue.replay import calendar,ZERO,LAGS
from ..direct_reserve_choice.execute import schedule
from .dynamic import Flow,sweep
from .replay import replay


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_dp.py","dynamic.py","replay.py",
         "../direct_repeated/training.json","../direct_repeated/study.py","../direct_queue/replay.py",
         "../direct_reserve_choice/decisions.json","../direct_reserve_choice/execute.py",
         "../direct_tick_skip/code.py","../direct_tick_skip/results.json","../direct_tick_fold/codec.py",
         "../direct_needed_bits/certificate.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def solve(flow,rows):
    real = {k:dict(polls=v["polls"],total=v["total"]) for k,v in rows.items()}
    result,limits = sweep(flow)
    out = dict(live=real,states=limits)
    p = min(r["polls"] for r in real.values())
    b = min(r["total"] for r in real.values())
    if result is None:
        out.update(open_polls=[0,p],open_bytes=[33+flow.n,b])
        return out
    check(result["few"][0]<=p and result["cheap"][1]<=b,"feasible references")
    for name,(polls,cost,witness) in result.items():
        v = replay(flow,witness)
        check(v is not None and v[:2]==(polls,cost),"literal encoding and forced replay")
        out[name] = dict(polls=polls,total=cost,assignment=root(list(witness)),frames=v[2])
    return out


def run(stage,archive,order):
    check(stage=="score" and order in ("0","1"),"stage")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    trained = json.loads((HERE/"../direct_repeated/training.json").read_bytes())
    anchor = json.loads((HERE/"../direct_reserve_choice/decisions.json").read_bytes())["stability"]["selected"]["worst"]
    prior = json.loads((HERE/"../direct_tick_skip/results.json").read_bytes())
    out = dict(source=source,prior=root(prior),panels={})
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        tasks = data(archive,d,False)
        dates = calendar(tasks,ZERO)
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        panel = out["panels"][d] = {}
        for lag in LAGS:
            for mode,keyed in (("global",False),("keyed",True)):
                key = f"{mode}/{lag}"
                rows = {k:prior["panels"][d][key+"/"+k] for k in ("eager","guard","one")}
                actions = schedule(tasks,dates,rate,keyed,lag,anchor,60,False)[2]
                check(all(r["actions"]==root(actions) for r in rows.values()),"frozen actions")
                panel[key] = solve(Flow(tasks,dates,actions,rate,anchor,keyed,lag),rows)
    return out


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
