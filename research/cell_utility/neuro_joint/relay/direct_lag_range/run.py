from hashlib import sha256
from pathlib import Path
from fractions import Fraction as F
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check,serialize,TEACHERS
from ..direct_repeated.run import HERE as BASIS,lock as training_lock
from ..direct_queue.run import HERE as QUEUE,lock as queue_lock
from ..direct_queue.replay import ZERO,LAGS,calendar,route
from .sweep import partition,compact
from .metrics import table,merge,describe


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_lag.py","sweep.py","metrics.py",
         "../direct_repeated/training.json","../direct_repeated/run.py","../direct_repeated/study.py",
         "../direct_queue/state.py","../direct_queue/replay.py","../direct_queue/run.py",
         "../direct_queue/results.json","../direct_queue/decisions.json",
         "../direct_calendar_teacher/observed.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def grid(tasks,held,dates,prior,keyed,pieces,reference,name):
    for lag in LAGS[:-1]:
        audit,actions,events = route(tasks,held,dates,prior,keyed,lag)
        old = reference[f"{name}/{lag}"]
        check(audit["placement"]==old["placement"] and audit["receipts"]==old["receipts"],"queue archive")
        _,path,returns = next(item for item in pieces if item[0]>=lag*1000000)
        check(tuple(a[2] for a in actions)==path,"grid choices")
        check(tuple(e[3] for e in events if e[0])==tuple(v[2] for v in returns),"ordered bits")
        check(len(returns)==audit["consumed"],"updates")
        pending = dict(enumerate(path))
        for j,s,z in returns:
            check(s<j and s in pending,"pending")
            pending.pop(s)


def run(stage,archive,order):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("select","score") and order in ("0","1"),"stage")
    trained = json.loads((BASIS/"training.json").read_bytes())
    record = json.loads((QUEUE/"decisions.json").read_bytes())
    old = json.loads((QUEUE/"results.json").read_bytes())
    check(trained["source"]==training_lock() and record["source"]==queue_lock() and
          old["prior"]==root(record),"previous studies")
    domains = DOMAINS[::-1] if order=="1" else DOMAINS
    frozen = dict(source=source,prior=root(old),roster={})
    work = {}
    for d in domains:
        train,held = (data(archive,d,v) for v in (True,False))
        tasks = train|held
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        local = frozen["roster"][d] = {}
        work[d] = {}
        for regime,prior,active in (("cold",None,tasks),("warm",rate,held)):
            dates = calendar(active,ZERO)
            for mode,keyed in (("global",False),("keyed",True)):
                name = f"{regime}/{mode}"
                pieces,points = partition(active,dates,prior,keyed)
                grid(active,held,dates,prior,keyed,pieces,record["roster"][d]["main"],name)
                local[name] = compact(pieces,points)
                work[d][name] = (held,dates,pieces,trained["teachers"][d]["order"][0])
    if stage=="select":
        return frozen
    check(frozen==json.loads((HERE/"decisions.json").read_bytes()),"choices")
    tables = {d:{name:table(*args) for name,args in items.items()} for d,items in work.items()}
    panels = {}
    for label in (*DOMAINS,"pooled"):
        domains = DOMAINS if label=="pooled" else (label,)
        previous = old["held"][label]["counts"]
        reference = {k:previous[k] for k in (*TEACHERS,"leader")}
        panels[label] = {}
        for name in tables[DOMAINS[0]]:
            rows = merge([tables[d][name] for d in domains])
            for lag in LAGS[:-1]:
                ref = previous[f"{name}/{lag}"]
                current = next(item[2] for item in rows if item[0]>=lag*1000000)
                check(all(F(ref[k])==v for k,v in current.items() if k!="consumed"),"grid metrics")
            panels[label][name] = describe(rows,reference)
    return serialize(dict(source=source,prior=root(frozen),panels=panels))


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
