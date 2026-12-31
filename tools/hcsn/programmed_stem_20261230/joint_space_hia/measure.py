"""Replay the frozen timing harness for the new fields only."""
from pathlib import Path
import json
import sys
import os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from space_forward import PRIOR,field_inputs,age_native,bind,require,SPACE
from timing import run,status,now
require(Path(sys.modules["timing"].__file__).resolve()==PRIOR/"timing.py","timing import")


if __name__=="__main__":
    cpus = sorted(os.sched_getaffinity(0))
    core = cpus[len(cpus)//2]
    os.sched_setaffinity(0,{core})
    begin = status()
    a,c = now()
    with age_native.build() as (fn,receipt):
        b,d = now()
        entries = [run(fn,inputs,tag) for inputs,_ in field_inputs()
                   if "_m0_" in inputs[0]["key"] for tag in (0,1)]
    finish = status()
    require(len(entries)==8 and begin["threads"]==finish["threads"]==1)
    bind()
    report = dict(start=begin,end=finish,build=receipt,core=core,setup_ns=[b-a,d-c],
                  records=entries,inputs=SPACE)
    text = json.dumps(report,sort_keys=True,allow_nan=False,indent=1)+"\n"
    if len(sys.argv)==2:
        with Path(sys.argv[1]).open("x") as fp:
            fp.write(text)
    else:
        print(text,end="")
