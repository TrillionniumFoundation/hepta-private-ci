from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check
from ..direct_queue.replay import calendar,ZERO,LAGS
from .play import play,MODES
from .test_game import examples


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","game.py","play.py","test_game.py",
         "../direct_repeated/training.json","../direct_repeated/study.py","../direct_queue/replay.py",
         "../direct_reserve_choice/decisions.json","../direct_tick_skip/code.py","../direct_tick_skip/results.json",
         "../direct_tick_fold/codec.py","../direct_poll_bound/results.json","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def summary(result):
    rows = result["summary"]
    return dict(polls=result["polls"],wire=result["wire"],drain=result["drain"],
                measured_bytes=sum(r[2] for r in rows),
                sum_local_bytes=sum(r[0] for r in rows),sum_local_polls=sum(r[1] for r in rows),
                max_local_bytes=max(r[0] for r in rows),max_local_polls=max(r[1] for r in rows),
                multiple=sum(r[3]>1 for r in rows),idle=sum(r[3]==0 for r in rows))


def run(stage,archive,order):
    check(stage in ("select","score") and order in ("0","1"),"stage")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    trained = json.loads((HERE/"../direct_repeated/training.json").read_bytes())
    anchor = json.loads((HERE/"../direct_reserve_choice/decisions.json").read_bytes())["stability"]["selected"]["worst"]
    prior = json.loads((HERE/"../direct_tick_skip/results.json").read_bytes())
    bound = json.loads((HERE/"../direct_poll_bound/results.json").read_bytes())
    check(bound["prior"]==root(prior),"stored DP")
    frozen = dict(source=source,prior=root(bound),panels={})
    work = {}
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        tasks = data(archive,d,False)
        dates = calendar(tasks,ZERO)
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        panel = frozen["panels"][d] = {}
        raw = work[d] = {}
        for lag in LAGS:
            for p,keyed in (("global",False),("keyed",True)):
                key = f"{p}/{lag}"
                configs = panel[key] = {}
                results = raw[key] = {}
                for mode in MODES:
                    cfg,r = play(tasks,dates,rate,anchor,keyed,lag,mode)
                    previous = prior["panels"][d][key+("/guard" if mode=="parallel" else "/one")]
                    check(cfg["actions"]==previous["actions"] and r["delivered"]==previous["delivered_values"],
                          "verified action/receipt stream")
                    if mode in ("mass","parallel"):
                        check((r["polls"],r["wire"])==(previous["polls"],previous["total"]),"protocol replay")
                    results[mode] = r
                    configs[mode] = cfg
    if stage=="select":
        return frozen
    check(frozen==json.loads((HERE/"decisions.json").read_bytes()),"selection lock")
    out = dict(source=source,prior=root(frozen),examples=examples(),panels={})
    for d,items in work.items():
        out["panels"][d] = {}
        for key,runs in items.items():
            summaries = {mode:summary(r) for mode,r in runs.items()}
            base = bound["panels"][d][key]
            for item in summaries.values():
                item["extra_polls"] = item["polls"]-base["few"]["polls"]
                item["extra_bytes"] = item["wire"]-base["cheap"]["total"]
                check(min(item["extra_polls"],item["extra_bytes"])>=0,"offline bound")
            out["panels"][d][key] = summaries
    return out


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
