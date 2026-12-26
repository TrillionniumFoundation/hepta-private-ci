from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check
from ..direct_queue.replay import calendar,ZERO,LAGS
from .dispatch import trial


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_pipe.py","channel.py","dispatch.py",
         "../direct_repeated/training.json","../direct_repeated/study.py","../direct_queue/state.py",
         "../direct_queue/replay.py","../direct_bit_cover/query.py","../direct_bit_cover/decisions.json",
         "../direct_needed_bits/certificate.py","../direct_needed_bits/decisions.json",
         "../direct_reserve_choice/decisions.json","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def load(path):
    return json.loads((HERE/path).read_bytes())


def run(stage,archive,order,timing):
    check(stage=="replay" and order in ("0","1"),"stage")
    source = lock()
    check(source==load("source.json"),"source")
    trained = load("../direct_repeated/training.json")
    prior = load("../direct_needed_bits/decisions.json")
    active = load("../direct_bit_cover/decisions.json")
    anchor = load("../direct_reserve_choice/decisions.json")["stability"]["selected"]["worst"]
    out = dict(source=source,prior=root(active),panels={})
    clocks = {}
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        start = perf_counter_ns()
        tasks = data(archive,d,False)
        dates = calendar(tasks,ZERO)
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        times = clocks[d] = dict(prepare_ns=perf_counter_ns()-start,runs={})
        cases = out["panels"][d] = {}
        choices = {k:prior["roster"][d]["profiles"][k+"/first"]["counts"] for k in active["roster"][d]}
        names = [("counter","global",None),("counter_sync","global",None)]
        names += [(m,p,lag) for lag in LAGS for p in ("global","keyed")
                  for m in ("push","stop","known","ready")]
        for mode,p,lag in names[::-1] if order=="1" else names:
            item = f"{p}/{lag}"
            tag = item+"/"+mode
            expected = active["roster"][d][item]
            q = choices[item]
            row,performance = trial(mode,dates,tasks,rate,lag,anchor,p=="keyed")
            check(row["actions"]==expected["actions"],"static or active replay")
            if mode in ("known","ready"):
                check(row["questions"]==expected["purchases"] and
                      row["purchased"]==expected["queried"],"purchases")
            n = len(dates)
            assumed = n if mode=="push" else 0 if mode.startswith("counter") else q["subscribe_until"]
            check(assumed==row["subscriptions"],"subscriptions")
            controls = 2*assumed if mode in ("ready","push","stop") and lag is not None else 0
            check(row["application"]==2*n+4*row["purchased"]+controls,"traffic")
            row["key_external_once"] = 32*len(tasks) if p=="keyed" else 0
            cases[tag] = row
            times["runs"][tag] = performance
    Path(timing).write_bytes(encoded(clocks)+b"\n")
    return out


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
