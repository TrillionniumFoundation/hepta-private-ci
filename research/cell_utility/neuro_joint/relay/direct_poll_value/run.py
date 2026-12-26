from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check,serialize
from ..direct_queue.replay import ZERO,calendar
from ..direct_poll_curve.run import lock as traces
from ..direct_poll_curve.sweep import partition
from .measure import calculate,analyze


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","price.py","measure.py","test_value.py",
         "../direct_repeated/scoring.py","../direct_lag_range/metrics.py","../direct_five_slots/measure.py",
         "../direct_five_slots/results.json","../direct_poll_curve/decisions.json",
         "../direct_poll_curve/run.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    check(stage=="score" and order in ("0","1"),"arguments")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    trained = json.loads((HERE/"../direct_repeated/training.json").read_bytes())
    anchor = json.loads((HERE/"../direct_reserve_choice/decisions.json").read_bytes())["stability"]["selected"]["worst"]
    old = json.loads((HERE/"../direct_poll_curve/decisions.json").read_bytes())
    control = json.loads((HERE/"../direct_five_slots/results.json").read_bytes())
    check(old["source"]==traces(),"curve")
    out = dict(source=source,prior=root(old),panels={})
    all_groups = {}
    keys = tickets = 0
    for d in DOMAINS[::-1] if order=="1" else DOMAINS:
        tasks = data(archive,d,False)
        dates = calendar(tasks,ZERO)
        keys += len(tasks)
        tickets += len(dates)
        rate = tuple(map(F,trained["teachers"][d]["rate"]))
        leader = trained["teachers"][d]["order"][0]
        group = all_groups[d] = {}
        for label,keyed in (("global",False),("keyed",True)):
            pieces,r = partition(tasks,dates,rate,keyed,anchor)
            check(r==old["panels"][d][label],"historical traces")
            group[label] = calculate(tasks,dates,pieces,leader)
    check(keys==55 and tickets==220 and len(DOMAINS)==2,"control layout")
    for label in ("global","keyed"):
        out["panels"][label] = analyze([all_groups[d][label] for d in DOMAINS],
                                       control["response"][label],control["controls"],label=="keyed")
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
