"""Choose and commit both fixed arms on every sampled independent endpoint before scoring."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import draw as d

HERE,check,t=d.HERE,d.check,d.t
FILES=("PLAN.md","__init__.py","draw.py","test_draw.py","select.py","test_select.py",
       "score.py","test_score.py","audit.py","test_audit.py","apply.py","test_apply.py",
       "../student_teacher_invariance/tables.py","../student_teacher_invariance/tables.json",
       "../student_teacher_invariance/marginals.py","../student_teacher_invariance/marginals.json",
       "../student_teacher_invariance/transfer.json","../student_teacher_renewal/results.json",
       "../student_teacher_exchange/generate.cc","../student_teacher_exchange/projection.json",
       "../student_teacher_exchange/generator.py","../student_teacher_exchange/evaluate.py",
       "../student_teacher_alphabet/fit.py","../student_teacher_response/policy.py",
       "../student_teacher_duo/audit.json","../student_teacher_stopping/policy.py",
       "../student_teacher_tilt/constants.json")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def combine(batches):
    check(len(batches)==d.BATCHES and all(0<=x["changed"]<=x["rows"]==d.ROWS for x in batches))
    digest=sha256(json.dumps(batches,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return dict(total=sum(x["rows"] for x in batches),ties=sum(x["ties"] for x in batches),
                changed=sum(x["changed"] for x in batches),digest=digest,batches=batches)


def run(path):
    start=t.start()
    files=identity()
    seed,source=d.entropy()
    check(d.BATCHES==256 and d.ROWS==6144 and d.TOTAL==1572864)
    law,criteria=d.cdf()
    model=d.frozen(path)
    clock=dict(setup=t.elapsed(start),streams={})
    result={}
    with d.library() as fn:
        for kind in d.KINDS:
            entries=[]
            times=[]
            for i in range(d.BATCHES):
                before=t.start()
                sample=d.observed(fn,law,criteria[kind],seed,kind,i)
                measured=t.elapsed(before)
                before=t.start()
                arms=d.choose(model,sample.keys,sample.peers)
                cost=t.elapsed(before)
                entries.append(d.describe(sample.evidence,arms))
                times.append(dict(draw=measured,choice=cost))
                if i%32==31:
                    print(kind,i+1,file=sys.stderr,flush=True)
            result[kind]=combine(entries)
            clock["streams"][kind]=times
    check(files==identity() and d.entropy()[1]==source)
    clock["total"]=t.elapsed(start)
    return dict(files=files,entropy=source,records=result,numpy=d.np.__version__),clock


if __name__=="__main__":
    record,clock=run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,separators=(",",":")),file=out)
    print(json.dumps(record,sort_keys=True,separators=(",",":")))
