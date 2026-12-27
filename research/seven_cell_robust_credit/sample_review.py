"""Verify two independent durable transcripts and their controller, then recover predictions."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

from sample_calendar import check,wire
from sample_contract import active,answers,collect,panel,release,synthetic,verify_finish
from sample_peer import REQUIRED


def packets(raw,who,status,ix):
    seq=[json.loads(z) for z in raw.splitlines()]
    check(b"".join(wire(x) for x in seq)==raw)
    elapsed,flow,data=zip(*seq)
    check(list(elapsed)==sorted(set(elapsed)) and min(elapsed)>=0)
    check(data[0]==["ready",who,ix,*status["before"]] and status["before"][0]==REQUIRED)
    check(data[-1]==["end",who,ix,status["after"]])
    check(status["after"]["usage_usec"]>=status["before"][1]["usage_usec"])
    if who=="actor":
        check(flow==("out","in","out","in","out","in","out","out"))
        return data[1:7],None
    check(flow==("out","in","out","in","out","in","out","in","verified","out"))
    check(data[1]==["start",ix])
    return data[2:8],data[8]


def replay(frames,ix,data):
    assigned,b,labels,c,outcomes,finish=frames
    check(assigned==["batch",panel(ix,data)])
    rows=active(ix,assigned[1])
    for stage,req,resp in (("B",b,labels),("C",c,outcomes)):
        check(resp==release(data,req,stage,rows))
        answers(resp,stage,req[1])
    check(not {v[1] for v in b[1]}&{v[1] for v in c[1]})
    check(not {v[2] for v in b[1]}&{v[2] for v in c[1]})
    return verify_finish(finish,c,data)


def mutate(frames,ix,data):
    def test(key,change):
        dst=deepcopy(list(frames))
        change(dst)
        try:
            replay(dst,ix,data)
        except (ValueError,IndexError,TypeError):
            return key
        raise ValueError("accepted changed "+key)
    def flip(row,pos):
        row[pos]=1-row[pos]
    def substitute(row,pos):
        row[pos]="0"*64
    return [
        test("missing",lambda x:x[0][1].pop()),
        test("duplicate",lambda x:x[1][1].append(x[1][1][0])),
        test("ticket",lambda x:substitute(x[1][1][0],0)),
        test("wrong-stage",lambda x:x[1].__setitem__(0,"C")),
        test("commitment",lambda x:substitute(x[1][1][0],2)),
        test("wrong-return",lambda x:substitute(x[2][1][0],1)),
        test("outcome",lambda x:flip(x[2][1][0],2)),
        test("retention",lambda x:flip(x[3][1][0],5)),
        test("C-output",lambda x:x[3][1][0].__setitem__(3,-1)),
        test("C-outcome",lambda x:flip(x[4][1][0],2)),
        test("cold-answer",lambda x:substitute(x[5][1][0][0],3)),
        test("cold-bundle",lambda x:x[5][1][0].__setitem__(2,"other")),
    ]


def audit(rec,actor,scorer,data):
    ix=rec["ix"]
    check(rec["complete"] is True and set(rec["streams"])=={"actor","scorer"})
    check(all(v==[0,0,sha256(b"").hexdigest()] for v in rec["streams"].values()))
    check(rec["program"]!="sim" or ix>=3)
    frames,_=packets(actor,"actor",rec["status"]["actor"],ix)
    other,stamp=packets(scorer,"scorer",rec["status"]["scorer"],ix)
    check(frames==other and sha256(b"".join(map(wire,frames))).hexdigest()==rec["channel"])
    check(replay(frames,ix,data)==stamp)
    times=[v[2] for v in rec["marks"]]
    check(len(times)==6 and min(times)>0 and times==sorted(set(times)) and max(times)<rec["elapsed_ns"])
    check(rec["total_ns"]>rec["startup_ns"]+rec["elapsed_ns"])
    check([v[:2] for v in rec["marks"]]==[[tag,len(rows)] for tag,rows in frames])
    invalid=mutate(frames,ix,data)
    rows={k:dict(y=data[k],parent=q,pred=p,retained=kept)
          for k,run,key,p,q,kept in frames[3][1]}
    check(len(rows)==len(frames[5][1]))
    return dict(rows=rows,invalid=invalid,stamp=stamp,
                actor_sha=sha256(actor).hexdigest(),scorer_sha=sha256(scorer).hexdigest(),
                time_ns=rec["elapsed_ns"],total_ns=rec["total_ns"])


if __name__=="__main__":
    lab=Path(__file__).resolve().parent
    rec=json.loads((lab/"sample_echo_run.json").read_bytes())
    check(rec["ix"]==3 and rec["program"]=="sim")
    result=audit(rec,(lab/"sample_echo_actor.jsonl").read_bytes(),
                 (lab/"sample_echo_scorer.jsonl").read_bytes(),synthetic(3))
    sys.stdout.buffer.write(wire(result))
