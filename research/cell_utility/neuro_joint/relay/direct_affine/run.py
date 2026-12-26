from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_moments.replay import delta,tick
from ..direct_few.run import HERE as PREVIOUS,lock as baseline
from ..direct_telecom.freeze import freeze,read
from ..direct_telecom.targets import archive
from ..model import check
from .guard import ALLOWANCE
from .study import DRAWS,SEED,panel

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","EXCLUSION.md","PROOF.md","guard.py","study.py","run.py","test_guard.py",
         "../direct_few/source.json","../direct_few/results.json","../direct_few/run.py",
         "../direct_few/study.py","../direct_few/wire.py","../direct_telecom/frozen.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo,source,*args):
    start = tick()
    folder = Path(args[-1])
    folder.mkdir(parents=True,exist_ok=True)
    frozen = lock()
    check(frozen==json.loads((HERE/"source.json").read_bytes()),"binding")
    previous = json.loads((PREVIOUS/"results.json").read_bytes())
    check(baseline()==previous["source"],"source controls")
    bound,models,_ = freeze(source,*args[:-1])
    check(bound==read("frozen.json"),"frozen weights")
    before = tick()
    inputs,meta = archive(repo)
    check(meta==read("results.json")["metadata"],"same teachers")
    after = tick()
    results,timing = {},{}
    for k,prior in previous["panels"].items():
        name,order,count = k.split("_")
        results[k],timing[k] = panel(inputs[name],order=="last",int(count),models,prior)
    clocks = dict(rebuild=delta(start,before),extract=delta(before,after),total=delta(start,tick()),panels=timing)
    (folder/"timing.json").write_text(json.dumps(clocks,sort_keys=True,separators=(",",":")))
    success = all((v["interval"][1]<=1.e-4 if k=="affine" else v["interval"][1]<0)
                  for r in results.values() for k,v in r["compared"].items())
    return dict(source=frozen,panels=results,draws=DRAWS,seed=SEED,allowance=float(ALLOWANCE),success=success)


if __name__=="__main__":
    if len(sys.argv)==1:
        print(json.dumps(lock(),sort_keys=True,indent=1))
    else:
        print(json.dumps(run(*sys.argv[1:]),sort_keys=True,allow_nan=False,separators=(",",":")))
