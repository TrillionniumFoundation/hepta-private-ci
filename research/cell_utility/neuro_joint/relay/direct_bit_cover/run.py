from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
import scipy
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check
from ..direct_repeated.run import HERE as BASIS,lock as training_lock
from ..direct_needed_bits.run import HERE as PREVIOUS,lock as prior_lock
from ..direct_queue.replay import calendar,ZERO,LAGS
from .query import play
from .form import reports,earliest,inequalities,apply
from .solver import solve


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_cover.py","query.py","form.py","solver.py",
         "../direct_repeated/training.json","../direct_repeated/study.py","../direct_repeated/run.py",
         "../direct_queue/replay.py","../direct_queue/state.py","../direct_reserve_choice/decisions.json",
         "../direct_needed_bits/decisions.json","../direct_needed_bits/results.json",
         "../direct_needed_bits/run.py","../direct_needed_bits/certificate.py",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def analyze(tasks,prior,anchor,trace,keyed,counts,old):
    actions,context,purchases = trace
    truth = reports(tasks,actions,context)
    rows = inequalities(prior,actions,context,truth)
    chosen,certificate = solve(rows)
    apply(prior,actions,context,truth,chosen,anchor)
    direct = earliest(rows,actions,truth) if not keyed else None
    if direct is not None and direct["minimum"] is not None:
        check(certificate["lower"]<=direct["minimum"]<=certificate["upper"],"earliest")
    candidates = [len(purchases),*counts.values()]
    check(certificate["lower"]<=min(candidates),"global lower bound")
    check(certificate["upper"]>=old["offline_lower"],"previous lower bound")
    return dict(disclosed=certificate,returned=len(truth),causal=dict(width=len(purchases),**counts),
                previous_lower=old["offline_lower"],direct=direct,constraints=len(rows),
                shape=root(rows))


def run(stage,archive,order):
    check(stage in ("select","score") and order in ("0","1"),"stage")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    trained = json.loads((BASIS/"training.json").read_bytes())
    record = json.loads((PREVIOUS/"decisions.json").read_bytes())
    old = json.loads((PREVIOUS/"results.json").read_bytes())
    previous_anchor = json.loads((HERE/"../direct_reserve_choice/decisions.json").read_bytes())
    check(trained["source"]==training_lock() and record["source"]==prior_lock() and
          record["prior"]==root(previous_anchor) and old["prior"]==root(record),"prior studies")
    anchor = previous_anchor["stability"]["selected"]["worst"]
    frozen = dict(source=source,prior=root(old),roster={})
    work = {}
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        tasks = data(archive,d,False)
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        dates = calendar(tasks,ZERO)
        local = frozen["roster"][d] = {}
        cases = {}
        for lag in LAGS:
            for mode,keyed in (("global",False),("keyed",True)):
                name = f"{mode}/{lag}"
                local[name],trace = play(tasks,dates,rate,keyed,lag,anchor)
                older = record["roster"][d]["profiles"]
                check(all(local[name][k]==older[name+"/first"][k] for k in ("actions","arrivals")),
                      "earlier choices")
                counts = {policy:older[name+"/"+policy]["counts"]["purchases"] for policy in ("first","last")}
                cases[name] = (tasks,rate,anchor,trace,keyed,counts,old["outcomes"][d][name+"/first"])
        work[d] = cases
    if stage=="select":
        return frozen
    check(frozen==json.loads((HERE/"decisions.json").read_bytes()),"freeze")
    result = {d:{k:analyze(*args) for k,args in cases.items()} for d,cases in work.items()}
    return dict(source=source,prior=root(frozen),scipy=scipy.__version__,outcomes=result)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
