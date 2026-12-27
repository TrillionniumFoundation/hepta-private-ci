"""Apply the original risk, baseline and tie rules unchanged to both interpretations."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import amended as a
from .score import HERE,check,h,groups,assess,FIELDS,simplified

def run(repo):
    old = (HERE/"actions.json").read_bytes()
    bind,times,records,sizes = a.run(repo)
    check(json.loads(old)==bind)
    tick = h.now()
    cohorts = groups(sizes)
    studies = {}
    for schema in a.SEMANTICS:
        studies[schema] = assess({k:data[schema] for k,data in records.items()},cohorts)
    out = dict(actions=sha256(old).hexdigest(),fields=FIELDS,
               bytes={k:rows[2] for k,rows in cohorts.items()},
               studies=studies,exact=sha256(json.dumps(studies,sort_keys=True,
                                  default=str,separators=(",",":")).encode()).hexdigest())
    return simplified(out),dict(actions=times,score=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
