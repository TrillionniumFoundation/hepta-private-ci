"""Lock every stopping time before scoring the fresh panels."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from . import certificate as cert,replay as r

HERE = cert.HERE
b,check = r.b,r.check
FILES = ("certificate.json","train.py","replay.py","test_replay.py","evaluate.py","test_evaluate.py",
         "../student_teacher_guard/selection.json","../student_teacher_guard/train.py")


def identity():
    report = json.loads((HERE/"certificate.json").read_bytes())
    check(report["files"]==cert.identity())
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def trial_seed():
    raw = (HERE/"seed.txt").read_bytes()
    seed = b.d.t.parse(raw)
    for directory in ("student_teacher_guard","student_teacher_feedback","student_teacher_fresh"):
        check(raw!=(HERE.parent/directory/"seed.txt").read_bytes())
    return seed,sha256(raw).hexdigest()


def timestamp():
    return perf_counter_ns(),process_time_ns()


def interval(start,end):
    return dict(wall=end[0]-start[0],cpu=end[1]-start[1])


def run():
    files = identity()
    start = timestamp()
    certificate,table = cert.build()
    check(json.loads(json.dumps(certificate))==json.loads((HERE/"certificate.json").read_bytes()))
    built = timestamp()
    seed,digest = trial_seed()
    groups,charges,clock = {},{},{}
    for category in r.COHORTS:
        began = timestamp()
        count = r.panel.COUNTS[category]
        meter = r.Meter()
        groups[category] = [r.simulate(seed,category,k,table,meter) for k in range(count)]
        charges[category] = meter.summary(count*48*r.CHECKS[-1])
        clock[category] = interval(began,timestamp())
    check(files==identity())
    clock["all"] = interval(start,timestamp())
    clock["rebuild"] = interval(start,built)
    return dict(files=files,seed=digest,panels=groups,meter=charges),clock


if __name__=="__main__":
    reports,clock = run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open("x") as f:
            print(json.dumps(clock,sort_keys=True,indent=2),file=f)
    print(json.dumps(reports,sort_keys=True,indent=2))
