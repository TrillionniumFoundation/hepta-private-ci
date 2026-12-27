from pathlib import Path
from hashlib import sha256
import sys,json
from prefix import root,encoded
from ..direct_poll_trade.run import lock as trade_lock,cover_lock,probe_lock
from ..direct_repeated.study import check,serialize
from .schedule import study


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","test_sequence.py","run.py","schedule.py",
         "../direct_poll_probe/run.py","../direct_poll_probe/results.json",
         "../direct_poll_cover/run.py","../direct_poll_cover/results.json",
         "../direct_poll_trade/run.py","../direct_poll_trade/results.json",
         "../direct_repeated/study.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    check(stage=="score" and order in ("0","1"),"arguments")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    parents = []
    for label,fn in (("probe",probe_lock),("cover",cover_lock),("trade",trade_lock)):
        previous = json.loads((HERE/f"../direct_poll_{label}/results.json").read_bytes())
        check(previous["source"]==fn(),"sources")
        if parents:
            check(root(parents[-1])==previous["prior"],"linked")
        parents.append(previous)
    return serialize(dict(source=source,prior=root(previous),**study(previous,parents[0],order=="1")))


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
