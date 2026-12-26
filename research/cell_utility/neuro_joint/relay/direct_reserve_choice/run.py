from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import check,data,serialize,TEACHERS
from ..direct_repeated.run import HERE as BASIS,lock as training_lock
from ..direct_queue.run import HERE as QUEUE,lock as queue_lock
from ..direct_queue.replay import calendar,ZERO,route,LAGS
from .anchor import sensitivity
from .execute import run_domain
from .summary import evaluate
from .bench import benchmark


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_reserve.py","anchor.py","execute.py",
         "summary.py","bench.py","../direct_repeated/training.json","../direct_repeated/study.py",
         "../direct_repeated/run.py","../direct_repeated/scoring.py",
         "../direct_queue/state.py","../direct_queue/replay.py","../direct_queue/score.py",
         "../direct_queue/run.py","../direct_queue/results.json","../direct_queue/decisions.json",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order,clockfile=None):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("select","score") and order in ("0","1"),"stage")
    trained = json.loads((BASIS/"training.json").read_bytes())
    record = json.loads((QUEUE/"decisions.json").read_bytes())
    old = json.loads((QUEUE/"results.json").read_bytes())
    check(trained["source"]==training_lock() and record["source"]==queue_lock() and
          old["prior"]==root(record),"previous studies")
    domains = DOMAINS[::-1] if order=="1" else DOMAINS
    train = {d:data(archive,d,True) for d in domains}
    fit,stability = sensitivity(train,trained["teachers"])
    selectors = stability["selected"]
    frozen = dict(source=source,prior=root(old),stability=serialize(stability),roster={})
    work = {}
    for d in domains:
        tasks = data(archive,d,False)
        frozen["roster"][d],paths = run_domain(tasks,fit[d],selectors)
        dates = calendar(tasks,ZERO)
        for mode,keyed in (("global",False),("keyed",True)):
            for lag in LAGS:
                audit,choices,events = route(tasks,tasks,dates,fit[d]["rate"],keyed,lag)
                previous = record["roster"][d]["main"][f"warm/{mode}/{lag}"]
                check(audit["placement"]==previous["placement"] and audit["receipts"]==previous["receipts"],
                      "previous placements")
                check((choices,events)==paths[f"{mode}/{lag}/None/credit"][1:],"unrestricted decisions")
        work[d] = (tasks,fit[d],paths)
    if stage=="select":
        check(clockfile is None,"scores only")
        return frozen
    check(frozen==json.loads((HERE/"decisions.json").read_bytes()),"choices")
    anchors = {d:TEACHERS[selectors["worst"]] for d in DOMAINS}
    out = evaluate(work,anchors,old)
    if clockfile is not None:
        Path(clockfile).write_bytes(encoded(benchmark(work))+b"\n")
    return serialize(dict(source=source,prior=root(frozen),**out))


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
