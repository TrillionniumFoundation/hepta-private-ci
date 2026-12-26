from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_moments.replay import tick,delta
from ..direct_telecom.freeze import freeze,read
from ..direct_telecom.targets import archive
from ..model import check
from .study import BUDGETS,DRAWS,SEED,panel


HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","run.py","study.py","wire.py","test_few.py",
         "../direct_telecom/frozen.json","../direct_telecom/targets.py","../direct_telecom/freeze.py",
         "../direct_telecom/results.json","../direct_rows/measure.py","../direct_rows/codec.py",
         "../direct_plane/wire.py","../direct_bitstar/protocol.py","../direct_shards/wire.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo,source,*args):
    start = tick()
    dest = Path(args[-1])
    dest.mkdir(parents=True,exist_ok=True)
    frozen = lock()
    check(frozen==json.loads((HERE/"source.json").read_bytes()),"binding")
    proof,models,_ = freeze(source,*args[:-1])
    check(proof==read("frozen.json"),"source models")
    old = tick()
    records,metadata = archive(repo)
    check(metadata==read("results.json")["metadata"],"exposed inputs")
    check(list(records["gpt"])==list(records["o4"]),"paired tasks")
    new = tick()
    cases,costs = {},{}
    for teacher,table in records.items():
        for reverse in (False,True):
            for n in BUDGETS:
                k = "_".join((teacher,"last" if reverse else "first",str(n)))
                cases[k],costs[k] = panel(table,reverse,n,models)
    clock = dict(rebuild=delta(start,old),projection=delta(old,new),panels=costs,total=delta(start,tick()))
    (dest/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    success = all(c["interval"][1]<0 for v in cases.values() for c in v["contrasts"].values())
    return dict(source=frozen,panels=cases,seed=SEED,draws=DRAWS,success=success)


if __name__=="__main__":
    if len(sys.argv)==1:
        print(json.dumps(lock(),indent=1,sort_keys=True))
    else:
        print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
