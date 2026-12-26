from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check
from ..direct_repeated.run import HERE as BASIS,lock as training_lock
from ..direct_reserve_choice.run import HERE as RESERVE,lock as reserve_lock
from ..direct_reserve_choice.execute import schedule
from ..direct_queue.replay import calendar,ZERO
from .replay import choose,audit


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","certificate.py","replay.py","test_bits.py",
         "../direct_repeated/training.json","../direct_repeated/study.py","../direct_repeated/run.py",
         "../direct_reserve_choice/decisions.json","../direct_reserve_choice/run.py",
         "../direct_reserve_choice/execute.py","../direct_queue/replay.py","../direct_queue/state.py",
         "../direct_five_slots/results.json","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    check(stage in ("select","score") and order in ("0","1"),"stage")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    trained = json.loads((BASIS/"training.json").read_bytes())
    record = json.loads((RESERVE/"decisions.json").read_bytes())
    check(trained["source"]==training_lock() and record["source"]==reserve_lock(),"prior studies")
    anchor = record["stability"]["selected"]["worst"]
    frozen = dict(source=source,prior=root(record),roster={})
    work = {}
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        tasks = data(archive,d,False)
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        dates = calendar(tasks,ZERO)
        frozen["roster"][d],paths = choose(tasks,dates,rate,anchor)
        work[d] = (tasks,dates,rate,paths)
    if stage=="select":
        return frozen
    check(frozen==json.loads((HERE/"decisions.json").read_bytes()),"assignments")
    results = {}
    for d,(tasks,dates,rate,paths) in work.items():
        out = results[d] = {}
        for k,trace in paths.items():
            mode,tag,_ = k.split("/")
            lag = int(tag) if tag!="None" else None
            _,digest,selected,_ = schedule(tasks,dates,rate,mode=="keyed",lag,anchor,60,False)
            prior = record["roster"][d]["roots"][f"{mode}/{tag}/60/no_credit"]
            check(digest==prior and selected==trace[0],"unchanged assignments")
            out[k] = audit(tasks,rate,anchor,trace)
    return dict(source=source,prior=root(frozen),outcomes=results)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
