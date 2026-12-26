from fractions import Fraction as F
from hashlib import sha256
from bisect import bisect_left
from datetime import timedelta
from pathlib import Path
from time import perf_counter_ns
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,bit,check
from ..direct_queue.replay import calendar,ZERO,LAGS
from ..direct_reserve_choice.execute import schedule
from ..direct_bit_pipe.dispatch import trial as original
from .issue import trial


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_tick.py","codec.py","wire.py","issue.py",
         "../direct_repeated/training.json","../direct_repeated/study.py","../direct_queue/replay.py",
         "../direct_reserve_choice/decisions.json","../direct_reserve_choice/execute.py",
         "../direct_bit_pipe/channel.py","../direct_bit_pipe/dispatch.py","../direct_bit_pipe/results.json",
         "../direct_needed_bits/certificate.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def expected(dates,tasks,rate,keyed,lag,anchor,count):
    _,_,actions,_ = schedule(tasks,dates,rate,keyed,lag,anchor,60,False)
    returned = []
    if lag is not None:
        starts = [v[0] for v in dates]
        for seq,(k,t,i,_,_) in enumerate(actions[:count]):
            tick = bisect_left(starts,dates[seq][4][i]+timedelta(seconds=lag),lo=seq+1)
            returned.append((tick,seq,bit(tasks[k][i][t])))
    return root(sorted(returned))


def base_case(dates,tasks,rate,keyed,lag,anchor,previous):
    row,clocks = original("stop",dates,tasks,rate,lag,anchor,keyed)
    check(row=={k:v for k,v in previous.items() if k!="key_external_once"},"old wire")
    wall,cpu = clocks["wall"],clocks["dispatcher"]
    return (dict(actions=row["actions"],total=row["forward"]+row["backward"],
                 forward=row["forward"],backward=row["backward"],control=row["control"],
                 separate=row["bytes"]["out_assign"],payload=row["bytes"].get("in_push",0),
                 subscribed=row["subscriptions"],late=row["late_frames"],lost=row["lost_attempts"]),
            dict(setup=wall["start_ns"],replay=wall["replay_ns"],teardown=wall["end_ns"],
                 total=wall["total_ns"],cpu=cpu["total_ns"],replay_cpu=cpu["replay_ns"],workers=cpu["worker_ns"]))


def run(stage,archive,order,clockfile):
    check(stage=="replay" and order in ("0","1"),"stage")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    trained = json.loads((HERE/"../direct_repeated/training.json").read_bytes())
    anchor = json.loads((HERE/"../direct_reserve_choice/decisions.json").read_bytes())["stability"]["selected"]["worst"]
    prior = json.loads((HERE/"../direct_bit_pipe/results.json").read_bytes())
    out = dict(source=source,prior=root(prior),panels={})
    timing = {}
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        start = perf_counter_ns()
        tasks = data(archive,d,False)
        dates = calendar(tasks,ZERO)
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        times = timing[d] = dict(prepare_ns=perf_counter_ns()-start,runs={})
        panel = out["panels"][d] = {}
        cases = [(m,p,lag) for lag in LAGS for p in ("global","keyed") for m in ("old","single","fold","group")]
        for mode,p,lag in cases[::-1] if order=="1" else cases:
            key = f"{p}/{lag}"
            previous = prior["panels"][d][key+"/stop"]
            if mode=="old":
                row,perf = base_case(dates,tasks,rate,p=="keyed",lag,anchor,previous)
            else:
                row,perf = trial(mode,dates,tasks,rate,lag,anchor,p=="keyed")
                check(row["actions"]==previous["actions"] and row["subscribed"]==previous["subscriptions"],
                      "same dispatch")
                check(row["late"]==previous["late_frames"] and row["lost"]==previous["lost_attempts"],
                      "same arrivals")
                check(row["receipts"]==expected(dates,tasks,rate,p=="keyed",lag,anchor,row["subscribed"]),
                      "same returns")
            tag = key+"/"+mode
            row["external_key_once"] = previous["key_external_once"]
            panel[tag] = row
            times["runs"][tag] = perf
    Path(clockfile).write_bytes(encoded(timing)+b"\n")
    return out


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
