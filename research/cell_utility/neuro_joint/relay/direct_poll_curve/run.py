from hashlib import sha256
from pathlib import Path
from fractions import Fraction as F
import json,sys
from prefix import DOMAINS,root,encoded
from ..direct_repeated.study import data,check
from ..direct_queue.replay import ZERO,LAGS,calendar
from .sweep import partition,MODES
from .compare import compare


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","sweep.py","test_curve.py","compare.py",
         "../direct_queue/replay.py","../direct_queue/test_queue.py","../direct_tick_fold/codec.py",
         "../direct_lag_range/sweep.py","../direct_repeated/study.py","../direct_repeated/training.json",
         "../direct_reserve_choice/decisions.json","../direct_poll_game/results.json",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def grid(reference,pieces,label):
    for lag in LAGS[:-1]:
        totals = next(v for end,path,frames,v in pieces if end>=lag*1000000)
        for mode in ("mass","parallel"):
            prior = reference[label+"/"+str(lag)][mode]
            v = totals[MODES.index(mode)]
            check((v[0],v[1],v[4])==tuple(prior[k] for k in ("polls","wire","drain")),"prior grid")


def run(stage,archive,order):
    check(stage in ("select","score") and order in ("0","1"),"arguments")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    trained = json.loads((HERE/"../direct_repeated/training.json").read_bytes())
    anchor = json.loads((HERE/"../direct_reserve_choice/decisions.json").read_bytes())["stability"]["selected"]["worst"]
    previous = json.loads((HERE/"../direct_poll_game/results.json").read_bytes())
    frozen = dict(source=source,prior=root(previous),panels={})
    groups = {}
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        tasks = data(archive,d,False)
        dates = calendar(tasks,ZERO)
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        panel = frozen["panels"][d] = {}
        paths = groups[d] = {}
        for label,keyed in (("global",False),("keyed",True)):
            paths[label],panel[label] = partition(tasks,dates,rate,keyed,anchor)
            grid(previous["panels"][d],paths[label],label)
    if stage=="select":
        return frozen
    check(frozen==json.loads((HERE/"decisions.json").read_bytes()),"frozen")
    out = dict(source=source,prior=root(frozen),panels={})
    for group in (*DOMAINS,"pooled"):
        domains = DOMAINS if group=="pooled" else [group]
        out["panels"][group] = {mode:compare([groups[d][mode] for d in domains])
                                for mode in ("global","keyed")}
    return out


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
