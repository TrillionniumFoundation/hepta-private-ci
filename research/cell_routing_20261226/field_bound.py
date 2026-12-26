"""Bounds for alternative message spaces, checked on the original row order."""
import json
from pathlib import Path
import sys

from argument_eval import read
from field_message import extend,message,recode,MODES
from method_stage import sources
from prefix import require
from score_bound import make
from score_opt import find
from score_verify import examine

LOCK = ("FIELD_POOL_PLAN.md","field_message.py","field_bound.py","argument_eval.py","score_opt.py",
        "score_verify.py","score_bound.py","score_verified.json")


def run(folder,work,reverse):
    d,pred,_ = read(folder,work)
    more = message(d.x,d.bound)
    out = {}
    for mode in reversed(MODES) if reverse else MODES:
        z,keys = recode(extend(d,more,mode))
        proof = find(make(z,pred,True))
        report = examine(z,pred,True,proof)
        out[mode] = dict(keys=keys,proof=proof,verified=report)
    q = {k:v["verified"]["optimum"] for k,v in out.items()}
    require(272==q["old"]<=q["ordinal"]<=q["both"]<=412 and q["old"]<=q["pooled"]<=q["both"],"refinement")
    return dict(code=sources(LOCK),results=out)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3]))),
                     sort_keys=True,separators=(",",":")))
