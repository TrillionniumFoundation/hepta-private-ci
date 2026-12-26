"""Deterministic signature of a public lookup table. Rebuild before reading any trial stream."""
from hashlib import sha256
import json
from pathlib import Path

from . import audit as audit

HERE = Path(__file__).parent
FILES = ("PLAN.md","online.py","test_online.py","audit.py","test_audit.py","certificate.py",
         "../student_teacher_passive/likelihood.py","../student_teacher_guard/law.py",
         "../student_teacher_guard/panel.py","../student_teacher_feedback/client.py",
         "../student_teacher_feedback/server.py","../student_teacher_optional/rules.py",
         "../student_teacher_passive/results.json")


def identity():
    return {file:sha256((HERE/file).read_bytes()).hexdigest() for file in FILES}


def build():
    files = identity()
    report,table = audit.compile_table()
    material = b"".join(item for actions in table.values() for item in actions)
    check = audit.check
    check(len(material)==audit.PACK*audit.N*report["worlds"])
    ordered = audit.o.p.n.root([(w.kind,w.before,w.observed,w.truth) for w in table])
    check(files==identity())
    summary = dict(files=files,order=ordered,menu=sha256(material).hexdigest(),bytes=len(material),audit=report)
    return summary,table


if __name__=="__main__":
    report,_ = build()
    print(json.dumps(report,sort_keys=True,indent=2))
