from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from . import field as f,split,device

FILES=("PLAN.md","__init__.py","field.py","split.py","device.py","run.py","test_field.py",
       "../student_teacher_crossmix/audit.json","../student_teacher_crossmix/models.json",
       "../student_teacher_crossguard/models.json","../student_teacher_crossguard/guard.py",
       "../student_teacher_crosslaw/exact.py","../student_teacher_crosscell/generator.py",
       "../student_teacher_crosscell/policy.py","../student_teacher_crosscell/judge.py")


def digest():
    return {name:sha256((f.HERE/name).read_bytes()).hexdigest() for name in FILES}


def start():
    return process_time_ns(),perf_counter_ns()


def elapsed(t):
    return [x-y for x,y in zip(start(),t,strict=True)]


def run():
    t=start()
    identity=digest()
    atoms,keys,weights,defaults,total,grammar=f.material()
    clock=dict(collect=elapsed(t))
    old=start()
    limits=split.evaluate(atoms,keys,weights,total,grammar)
    clock["limit"]=elapsed(old)
    old=start()
    deploy=device.evaluate(atoms,keys,weights,defaults)
    clock["pack"]=elapsed(old)
    clock["total"]=elapsed(t)
    f.check(identity==digest())
    return dict(files=identity,atoms=atoms,masks=f.bits(atoms),limits=limits,deploy=deploy),clock


if __name__=="__main__":
    f.check(len(sys.argv)==2)
    output,timing=run()
    with Path(sys.argv[1]).open("x") as sink:
        print(json.dumps(timing,sort_keys=True,indent=2),file=sink)
    print(json.dumps(output,sort_keys=True,indent=2))
