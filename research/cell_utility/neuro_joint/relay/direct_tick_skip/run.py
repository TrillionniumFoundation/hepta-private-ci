from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check,bit
from ..direct_queue.replay import calendar,ZERO,LAGS
from ..direct_reserve_choice.execute import schedule
from .dispatch import trial


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_skip.py","code.py","wire.py","dispatch.py",
         "../direct_repeated/training.json","../direct_repeated/study.py","../direct_queue/replay.py",
         "../direct_reserve_choice/decisions.json","../direct_reserve_choice/execute.py",
         "../direct_bit_pipe/channel.py","../direct_tick_fold/codec.py","../direct_tick_fold/results.json",
         "../direct_needed_bits/certificate.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order,clockfile):
    check(stage=="replay" and order in ("0","1"),"stage")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    trained = json.loads((HERE/"../direct_repeated/training.json").read_bytes())
    anchor = json.loads((HERE/"../direct_reserve_choice/decisions.json").read_bytes())["stability"]["selected"]["worst"]
    prior = json.loads((HERE/"../direct_tick_fold/results.json").read_bytes())
    out = dict(source=source,prior=root(prior),panels={})
    timings = {}
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        start = perf_counter_ns()
        tasks = data(archive,d,False)
        dates = calendar(tasks,ZERO)
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        times = timings[d] = dict(prepare_ns=perf_counter_ns()-start,runs={})
        panel = out["panels"][d] = {}
        cases = [("fixed","global",None)]
        cases += [(m,p,lag) for lag in LAGS for p in ("global","keyed") for m in ("eager","guard","one")]
        for mode,p,lag in cases[::-1] if order=="1" else cases:
            ref = prior["panels"][d][f"{p}/{lag}/group"]
            row,perf = trial(mode,dates,tasks,rate,lag,anchor,p=="keyed")
            check(row["actions"]==ref["actions"],"unchanged actions")
            if mode!="fixed":
                check(row["subscriptions"]==ref["subscribed"] and row["lost"]==ref["lost"],"subscriptions")
                _,_,full,_ = schedule(tasks,dates,rate,p=="keyed",lag,anchor,60,False)
                labels = [] if lag is None else [(j,bit(tasks[k][i][t]))
                                                for j,(k,t,i,*_) in enumerate(full[:row["subscriptions"]])]
                check(row["delivered_values"]==root(labels) and row["late"]==ref["late"],"eventual labels")
                if mode=="eager":
                    check(row["receipt_clock"]==ref["receipts"] and row["deferred"]==0,"eager clock")
            tag = f"{p}/{lag}/{mode}"
            row["external_key_once"] = ref["external_key_once"]
            panel[tag] = row
            times["runs"][tag] = perf
    Path(clockfile).write_bytes(encoded(timings)+b"\n")
    return out


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
