from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check
from ..direct_repeated.run import HERE as BASIS,lock as training_lock
from ..direct_reserve_choice.run import HERE as RESERVE,lock as reserve_lock
from ..direct_queue.replay import calendar,ZERO
from .slots import generate
from .measure import analyze


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","test_five.py","run.py","slots.py","measure.py","exact.py",
         "../direct_repeated/training.json","../direct_repeated/study.py","../direct_repeated/run.py",
         "../direct_repeated/scoring.py","../direct_reserve_choice/run.py","../direct_reserve_choice/execute.py",
         "../direct_reserve_choice/results.json","../direct_reserve_choice/decisions.json",
         "../direct_queue/replay.py","../direct_queue/state.py","../direct_lag_range/sweep.py",
         "../direct_lag_range/metrics.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    check(stage in ("select","score") and order in ("0","1"),"stage")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source lock")
    trained = json.loads((BASIS/"training.json").read_bytes())
    record = json.loads((RESERVE/"decisions.json").read_bytes())
    old = json.loads((RESERVE/"results.json").read_bytes())
    check(trained["source"]==training_lock() and record["source"]==reserve_lock() and
          old["prior"]==root(record),"previous study")
    anchor = record["stability"]["selected"]["worst"]
    check(anchor==2 and tuple(trained["teachers"][d]["order"][0] for d in DOMAINS)==(2,1),"roster")
    frozen = dict(source=source,prior=root(old),roster={})
    work = {}
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        tasks = data(archive,d,False)
        fit = trained["teachers"][d].copy()
        fit["rate"] = tuple(map(F,fit["rate"]))
        dates = calendar(tasks,ZERO)
        frozen["roster"][d],plans = generate(tasks,dates,fit,anchor,record["roster"][d])
        work[d] = (tasks,dates,fit["order"][0],anchor,plans)
    if stage=="select":
        return frozen
    check(frozen==json.loads((HERE/"decisions.json").read_bytes()),"frozen choices")
    return dict(source=source,prior=root(frozen),**analyze(work,old))


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
