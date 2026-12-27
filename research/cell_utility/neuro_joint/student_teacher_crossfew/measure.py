"""Keep the frozen decisions and scoring. Compare serialized bytes, including line ending."""
from .score import HERE,FIELDS,a,check,h,judge,simplified
from hashlib import sha256
from pathlib import Path
import json
import sys

def run(repo):
    raw = (HERE/"actions.json").read_bytes()
    recorded,clock,samples,groups = a.run(repo)
    check(raw==(json.dumps(recorded,sort_keys=True,indent=2)+"\n").encode())
    tick = h.now()
    result = judge(samples,groups)
    proof = sha256(json.dumps(result,default=str,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return dict(fields=FIELDS,actions=sha256(raw).hexdigest(),exact=proof,
                results=simplified(result)),dict(actions=clock,score=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,time = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(time,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
