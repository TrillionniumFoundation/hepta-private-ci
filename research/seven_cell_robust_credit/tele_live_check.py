"""Check the event protocol with the actual native observation kernel before the host run."""
from collections import Counter
import json
import os
from pathlib import Path
import struct
import sys
from priced_audit import solve
from tele_live import HERE,LOCK,Live,check,digest,dump,expected,link,pin,serve_case


def rejected(operation):
    try:
        operation()
    except ValueError:
        return
    raise AssertionError("expected rejection")


def post(repo,source):
    ops = link(repo,LOCK,"tele",owned:=[])
    # Unit test only. The host integration uses the separate, pinned HIA selection routine.
    ops["lineage_pick"] = lambda old,a,new,b,c: int(new<old)
    data = json.loads(source.read_bytes())
    check(digest(source)==json.loads((HERE/"tele_tapes.json").read_bytes())["inputs"],"receipt")
    reports = []
    states = Counter()
    try:
        for batch in data["bundle"]:
            for routes in data["alternatives"]:
                prices = [(serve_case(ops["tele_next"],x,routes[1])[2]-
                           serve_case(ops["tele_next"],x,routes[0])[2])//16 for x in batch[:6]]
                events,record = expected(prices)
                monitor = Live(batch,routes,ops)
                def send(tag,frame):
                    return monitor.exchange(tag,struct.pack("<Bqq" if tag=="gate" else "<BBBq",*frame))
                for tag,frame,answer in events:
                    reply = send(tag,frame)
                    check(answer==(reply[1] if tag=="gate" else struct.unpack("<BBq",reply)[2]),"protocol")
                v = monitor.result()
                check(v["host"]==solve(prices),"closed form")
                states["".join(map(str,record["adopted"]))] += 1
                reports.append(v)
                rejected(lambda:send("case",(4,0,0,0)))
                monitor = Live(batch,routes,ops)
                rejected(lambda:send("case",(2,0,1,2)))
                rejected(lambda:send("case",(4,0,0,0)))
                send("case",(1,0,1,0))
                rejected(lambda:send("case",(1,1,0,1)))
                send("case",(2,0,1,2))
                rejected(lambda:send("case",(3,0,1,0)))
        return dict(n=len(reports),sequences=states,history=pin(dump(reports)),
                    rejected=5*len(reports),unit_only=True,code={k:digest(HERE/k) for k in
                    ("tele_live_check.py","tele_live.py","tele_kernel.json","tele_tapes.json")})
    finally:
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(post(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
