"""Freeze fitting and serial validation before measuring held parallel behavior."""
import hashlib
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

from ..telecom import corpus
from . import schema,model

HERE = Path(__file__).resolve().parent


def emit(obj):
    print(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False))


def prepare(repo):
    start = clock()
    definitions,public = schema.official(repo)
    examples,_,roster = corpus.stage(repo,"fit")
    mapping = corpus.first_map(examples)
    rows = schema.records(examples,mapping,definitions)
    del examples
    methods = {m for r in rows for m in r.target}
    elapsed = dict(training_projection_ns=clock()-start)
    start = clock()
    student = model.train(rows,definitions)
    elapsed["fit_ns"] = clock()-start
    h = hashlib.sha256()
    for a in student.arrays():
        h.update(a.tobytes())
    h.update(json.dumps(sorted(student.support.items())).encode())
    h.update(json.dumps(mapping,sort_keys=True).encode())
    start = clock()
    check,_,_ = corpus.stage(repo,"calibrate",roster)
    serial = schema.records(check,mapping,definitions)
    elapsed["serial_projection_ns"] = clock()-start
    report = dict(schema=public,digest=h.hexdigest(),width=len(rows[0].x),
                  parameters=sum(a.size for a in student.arrays()),
                  parameter_bytes=sum(a.nbytes for a in student.arrays()),
                  hint_enabled=False,fit={},serial={})
    start = clock()
    for name,items in (("fit",rows),("serial",serial)):
        report[name]["proxy"] = model.proxy_accuracy(student,items)
        for i,source in enumerate(corpus.ROLES[:2]):
            report[name][source] = schema.summary([r for r in items if r.owner==i],definitions,methods)
    elapsed["serial_metrics_ns"] = clock()-start
    return report,elapsed,(student,roster,mapping,methods)


if __name__=="__main__":
    result,timing,_ = prepare(Path(sys.argv[1]))
    print(json.dumps(timing,sort_keys=True),file=sys.stderr)
    emit(result)
