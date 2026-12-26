from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.study import data,check,serialize
from ..direct_queue.replay import calendar,ZERO
from ..direct_five_slots.run import HERE as PRIOR,lock as previous_lock
from .envelope import times,reachable
from .labels import assess


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","envelope.py","labels.py","test_envelope.py",
         "../direct_five_slots/run.py","../direct_repeated/study.py","../direct_repeated/scoring.py",
         "../direct_queue/replay.py","../direct_calendar_teacher/observed.py",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("select","score") and order in ("0","1"),"stage")
    check(previous_lock()==json.loads((PRIOR/"source.json").read_bytes()),"five-slot study")
    all_tasks = {d:data(archive,d,False) for d in (DOMAINS[::-1] if order=="1" else DOMAINS)}
    starts = times(calendar(all_tasks["retail"],ZERO))
    sets,feasible = reachable(starts,5)
    sealed = dict(source=source,prior=root(previous_lock()),sets=len(sets),boxes=feasible,
                  starts=root(serialize(sorted(starts.items()))),
                  assignment=root(serialize(sorted(sets.items()))),
                  witnesses=serialize([(v[0],v[1],v[2],v[4]) for k,v in sorted(sets.items())]))
    if stage=="select":
        return sealed
    check(sealed==json.loads((HERE/"decisions.json").read_bytes()),"coverage")
    return dict(source=source,prior=root(sealed),**assess(all_tasks,starts,sets))


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
