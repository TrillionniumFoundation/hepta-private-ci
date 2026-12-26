from hashlib import sha256
from pathlib import Path
from fractions import Fraction as F
import json,sys
from prefix import DOMAINS,encoded,root
from ..direct_repeated.run import HERE as BASIS,lock as training_lock
from ..direct_calendar_teacher.run import HERE as CLOCK,lock as calendar_lock
from ..direct_repeated.study import check,data,serialize
from ..direct_calendar_teacher.observed import chronology
from .replay import decide
from .score import compare
from .bench import benchmark


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_queue.py","state.py","replay.py",
         "score.py","bench.py","../direct_repeated/source.json","../direct_repeated/training.json",
         "../direct_repeated/study.py","../direct_repeated/run.py","../direct_repeated/scoring.py",
         "../direct_calendar_teacher/observed.py","../direct_calendar_teacher/run.py",
         "../direct_calendar_teacher/decisions.json","../direct_calendar_teacher/results.json",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order,clockfile=None):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source lock")
    check(stage in ("select","score") and order in ("0","1"),"stage")
    trained = json.loads((BASIS/"training.json").read_bytes())
    old = json.loads((CLOCK/"decisions.json").read_bytes())
    reference = json.loads((CLOCK/"results.json").read_bytes())
    check(trained["source"]==training_lock() and old["source"]==calendar_lock() and
          reference["prior"]==root(old),"previous studies")
    frozen = dict(source=source,prior=root(reference),roster={},dates={})
    work = {}
    domains = DOMAINS[::-1] if order=="1" else DOMAINS
    for name in domains:
        train,held = (data(archive,name,v) for v in (True,False))
        frozen["dates"][name] = chronology(train|held)
        reference_rate = trained["teachers"][name]
        rate = tuple(map(F,reference_rate["rate"]))
        frozen["roster"][name],cases = decide(train,held,rate)
        work[name] = (train,held,reference_rate["order"][0],cases)
    if stage=="select":
        check(clockfile is None,"timing only after selection lock")
        return frozen
    check(frozen==json.loads((HERE/"decisions.json").read_bytes()),"choices")
    out = compare(work)
    if clockfile is not None:
        Path(clockfile).write_bytes(encoded(benchmark(work))+b"\n")
    return serialize(dict(source=source,prior=root(frozen),**out))


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
