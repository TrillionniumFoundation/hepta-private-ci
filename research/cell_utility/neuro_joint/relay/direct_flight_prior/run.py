from hashlib import sha256
from pathlib import Path
import json
import sys
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_meter.run import HERE as METER, lock as meter_lock
from ..direct_flight_cohort.run import HERE as IPC, lock as ipc_lock
from ..direct_flight_meter.pool import FIELDS
from .stream import HERE,lock as stream_lock,replay
from .learning import RULES,UNIT
from .compare import compare

FILES = ("__init__.py","PLAN.md","PROOF.md","learning.py","compare.py","stream.py","run.py",
         "test_update.py","stream_source.json","stream.json","../direct_flight_cohort/source.json",
         "../direct_flight_meter/source.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo,order,clock_path):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"program")
    previous = json.loads((METER/"results.json").read_bytes())
    controls = json.loads((IPC/"results.json").read_bytes())
    check(meter_lock()==previous["source"] and ipc_lock()==controls["source"]
          and controls["meter"]==digest(previous),"old paths")
    freeze = json.loads((HERE/"stream.json").read_bytes())
    check(freeze["source"]==stream_lock(),"stream source")
    results = dict(source=source,previous=digest(freeze),meter=digest(previous),ipc=digest(controls),
                   rules=list(RULES),fields=list(FIELDS),squared_error_divisor=UNIT**2)

    def fit(name,i,days,requests,outcomes,reverse,clocks):
        prior = previous[name]["observed"]["panels"][i]
        ipc = controls[name]["observed"]["panels"][i]
        row = compare(days,requests,outcomes,reverse,clocks,prior,ipc)
        results.setdefault(name,[]).append(row)

    recovered = replay(repo,order,clock_path,fit,freeze)
    check(recovered==freeze,"same stream path")
    return results


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
