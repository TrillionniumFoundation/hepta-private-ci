from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import sys,json
from prefix import encoded,root,DOMAINS
from ..direct_repeated.study import check,data
from ..direct_queue.replay import calendar,ZERO,LAGS
from .audit import audit


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","rank.py","audit.py","test_rank.py",
         "../direct_repeated/study.py","../direct_repeated/training.json","../direct_queue/replay.py",
         "../direct_reserve_choice/decisions.json","../direct_tick_fold/codec.py","../direct_tick_skip/code.py",
         "../direct_poll_game/game.py","../direct_poll_game/decisions.json","../direct_poll_game/results.json",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    check(stage=="score" and order in ("0","1"),"arguments")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    trained = json.loads((HERE/"../direct_repeated/training.json").read_bytes())
    anchor = json.loads((HERE/"../direct_reserve_choice/decisions.json").read_bytes())["stability"]["selected"]["worst"]
    old = json.loads((HERE/"../direct_poll_game/decisions.json").read_bytes())
    result = json.loads((HERE/"../direct_poll_game/results.json").read_bytes())
    check(result["prior"]==root(old),"decisions")
    out = dict(source=source,prior=root(result),panels={})
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        tasks = data(archive,d,False)
        prior = tuple(map(F,trained["teachers"][d]["rate"]))
        dates = calendar(tasks,ZERO)
        panel = out["panels"][d] = {}
        for lag in LAGS:
            for name,keyed in (("global",False),("keyed",True)):
                key = f"{name}/{lag}"
                panel[key] = audit(tasks,dates,prior,anchor,keyed,lag,
                                   old["panels"][d][key]["mass"],result["panels"][d][key]["mass"])
    return out


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
