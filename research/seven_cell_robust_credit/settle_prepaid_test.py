"""Exercise field failures, completion ordering and the original B boundary."""
import json
from pathlib import Path
import sys

from cache_tasks import encoded,require
from settle_panel import evidence,plan
from settle_prepaid import Prepaid
from settle_split import verify_reply
from settle_split_setup import combined
from settle_test import rejects
from settle_store import form


def controls(root):
    raw = (root/"public").read_bytes()
    ids = combined(root,raw)
    mode,questions = json.loads(raw)
    questions[1][0] = questions[0][0]
    rejects("assignment",combined,root,encoded([mode,questions]))
    request = [mode,1,"action"]
    rejects("score",verify_reply,request,[*request,True])
    rejects("echo",verify_reply,request,[mode,2,"action",0])
    first = form(ids,0,6)+"read"
    actions = plan(ids,0,first)
    votes = [1,0]*5
    identity = evidence(mode,0,actions,votes)
    rejects("first observed action",plan,ids,1,first)
    rejects("ten scores",evidence,mode,0,actions,[True,0]*5)
    rejects("binary pair",evidence,mode,0,actions,[0,0]*5)
    bad = Prepaid(mode,ids,lambda _:["paid",mode,1,identity[2],votes])
    rejects("payment",bad.reserve,0,"read")
    rejected = Prepaid(mode,ids,lambda q:["paid",*identity,votes] if q[0]=="book" else ["accepted",mode,1,identity[2]])
    rejects("action drift",rejected.ask,0,first,"")
    rejected.reserve(0,"read")
    rejects("reserve",rejected.reserve,0,"read")
    rejects("sequence",rejected.ask,1,actions[1],"")
    rejects("action drift",rejected.ask,0,form(ids,0,6)+"abstain","")
    rejects("completion",rejected.confirm,0,"read")
    for j,line in enumerate(actions):
        require(rejected.ask(j,line,"")== (votes[j],"new"),"step")
    rejects("sequence",rejected.ask,9,actions[9],"")
    rejects("completion",rejected.confirm,0,"abstain")
    rejects("acknowledgment",rejected.confirm,0,"read")
    rejects("previous settlement",rejected.wire,None,1)
    rejects("all panels",rejected.summary)
    return dict(mode=mode,refused=17)


if __name__=="__main__":
    print(json.dumps([controls(Path(v)) for v in sys.argv[1:]],sort_keys=True,indent=2))
