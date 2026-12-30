"""Score only after the disposable X server closes. No labels on the endpoint."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import random
import numpy as np

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from pen_cell import PenHead,read_rows

def check(cond):
    if not cond:
        raise RuntimeError("Unexpected test run")


def main(data,weights):
    x,y=read_rows(data,"test")
    a,b=[json.loads((here/(k+".json")).read_text()) for k in ("desktop","pocket4")]
    check(a.pop("platform")=="JVM+Linux" and b.pop("platform")=="Android+Linux" and a==b)
    ids=list(range(len(x)))
    random.Random(301226).shuffle(ids)
    ids=ids[:20]
    check(a["order"]==ids and a["accepted"]==10 and a["retries"]==1 and a["negative_cases"]==20)
    pred=PenHead.load(weights).logits(x[ids]).argmax(1)
    check(a["predictions"]==pred.tolist())
    target=y[ids]
    p=pred.reshape(-1,2)
    t=target.reshape(-1,2)
    ok=0
    cancelled=0
    for i,(n,name,s) in enumerate(a["outputs"]):
        check(i==n and name in ("subtract","add"))
        sign=1 if name=="add" else -1
        check(int(s)==(p[i,0]+sign*p[i,1])%10)
        right=int(s)==(t[i,0]+sign*t[i,1])%10
        ok+=int(right)
        cancelled+=int(right and np.any(p[i]!=t[i]))
    print(json.dumps(dict(test="post hoc system check, repeated handwriting examples",
          distinct_digits=len(ids),correct_digits=int((pred==target).sum()),
          distinct_tasks=len(p),correct_tasks=ok,both_digits_correct=int((p==t).all(1).sum()),
          correct_due_to_cancellation=cancelled,correct_operator_given_predictions=10,
          runs=2,successful_form_submissions_per_run=10,
          program_sha256=sha256((here/"run.py").read_bytes()).hexdigest()),
          indent=2,sort_keys=True))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
