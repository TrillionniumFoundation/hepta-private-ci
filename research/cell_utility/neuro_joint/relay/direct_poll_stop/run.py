from hashlib import sha256
from fractions import Fraction as F
from pathlib import Path
import json,sys
from prefix import root,encoded
from ..direct_repeated.study import data,check,serialize,prior
from .policy import partition
from .learn import training
from .measure import snapshot,analyze


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","policy.py","learn.py","measure.py","test_stop.py",
         "../direct_repeated/study.py","../direct_repeated/training.json","../direct_queue/replay.py",
         "../direct_queue/test_queue.py","../direct_lag_range/metrics.py","../direct_lag_range/sweep.py",
         "../direct_poll_curve/sweep.py","../direct_tick_fold/codec.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("train","select","score") and order in ("0","1"),"arguments")
    reverse = order=="1"
    d = "airline"
    train = data(archive,d,True)
    old = json.loads((HERE/"../direct_repeated/training.json").read_bytes())["teachers"][d]
    rates = tuple(map(F,old["rate"]))
    check(tuple(prior(train)["rate"])==rates,"published prior")
    fit = serialize(dict(source=source,**training(train,rates,reverse)))
    if stage=="train":
        return fit
    check(fit==json.loads((HERE/"training.json").read_bytes()),"training lock")
    tasks = data(archive,d,False)
    check(not set(train)&set(tasks) and len(tasks)==17,"held")
    traces,loss = partition(tasks,rates)
    frozen = serialize(dict(source=source,training=root(fit),**snapshot(traces,loss,fit,reverse)))
    if stage=="select":
        return frozen
    check(frozen==json.loads((HERE/"decisions.json").read_bytes()),"selection lock")
    return serialize(dict(source=source,prior=root(frozen),**analyze(tasks,traces,loss,fit,reverse)))


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
