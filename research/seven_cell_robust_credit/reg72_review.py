"""Offline replay of two durable stage transcripts, recovery outputs and a controller transcript."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from lineage_source import check,digest,wire
from reg72_contract import demo,ids,replay
from reg72_test import reject
from sample_peer_profile import REQUIRED


def read(data,status,ix,role):
    elapsed,flow,packets=zip(*data,strict=True)
    check(list(elapsed)==sorted(set(elapsed)) and min(elapsed)>=0)
    check(packets[0]==["ready",role,ix,*status["before"]] and status["before"][0]==REQUIRED)
    check(packets[-1]==["end",role,ix,status["after"]])
    check(status["after"]["usage_usec"]>=status["before"][1]["usage_usec"])
    check(status["after"]["pids.peak"]<=256 and status["after"]["memory.peak"]<=2**31)
    check(status["after"].get("memory.swap.peak",0)==0)
    if role=="actor":
        check(flow==("out","in","out","in","out","in","out","in","out","out"))
        return list(packets[1:-1]),None
    check(flow==("out","in","out","in","out","in","out","in","out","in","verified","out"))
    check(packets[1]==["start",ix])
    return list(packets[2:-2]),packets[-2]


def review(raw,known=None):
    control,actor,scorer=raw["relay"],raw["actor"],raw["scorer"]
    ix=control["ix"]
    check(control["complete"] and all(control["streams"][k][0]==0 for k in ("actor","scorer")))
    frames,_=read(actor,control["status"]["actor"],ix,"actor")
    independent,ack=read(scorer,control["status"]["scorer"],ix,"scorer")
    check(wire(frames)==wire(independent))
    channel=b"".join(wire(f) for f in frames)
    check(sha256(channel).hexdigest()==control["channel"])
    check([row[:2] for row in control["marks"]]==[[t,len(x)] for t,x in frames])
    times=[z[2] for z in control["marks"]]
    check(times==sorted(set(times)) and times[-1]<=control["elapsed_ns"]<=control["total_ns"])
    db={k:[a] for k,a in frames[0][1]}
    for reply in [frames[2],frames[4],frames[6]]:
        for k,stamp,y in reply[1]:
            db[k].append(y)
    if ix>=6:
        check(db==demo(ix))
    if known is not None:
        check(db=={k:known[k] for k in ids(ix)})
    receipt=replay(ix,db,frames)
    check(receipt==ack)
    refused=reject(ix,db,frames)
    return dict(ix=ix,label=control["label"],count=len(db),channel=control["channel"],
                verified=receipt,elapsed_ns=control["elapsed_ns"],refused=refused,
                actor=control["status"]["actor"]["after"],scorer=control["status"]["scorer"]["after"])


def transcript(path):
    raw=path.read_bytes()
    rows=[json.loads(line) for line in raw.splitlines()]
    check(b"".join(wire(a) for a in rows)==raw)
    return rows


if __name__=="__main__":
    values=[]
    for name in sys.argv[1:]:
        values.append(review(json.loads(Path(name).read_bytes())))
    check(len(values)>0)
    sys.stdout.buffer.write(wire(values))
