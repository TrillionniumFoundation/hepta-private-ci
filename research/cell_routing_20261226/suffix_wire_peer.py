"""One query at one source. Do not read host decisions or other source snapshots."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from suffix_inputs import LANG,body,sha,check
from suffix_remote import Local,training
from suffix_tail import packet,read
from suffix_compact import rounded,QUANT
from suffix_tail import validate


def q8(local,name,version,batch,challenge,raw):
    q = json.loads(raw)
    check(body(q)==raw,"canonical input")
    head,rows = validate(batch,challenge,q)
    check(head["states"][LANG.index(name)]==version,"retired state")
    label = dict(count=len(q["rows"]),source=name,state=version,query=sha(raw),
                 step=q["step"],batch=q["batch"],challenge=q["challenge"],format=QUANT)
    payload = bytearray()
    for idx,history in q["rows"]:
        h = rows[idx]+bytes(history)
        a,b = local.prefix(h)
        vector,d = local.table(h[-6:])
        payload.extend(rounded((a,b*d,vector)))
    return body(label)+payload


def emit(folder,batch,challenge,mode,src,dest):
    query,first,second = read([src,batch,challenge])
    t0 = perf_counter_ns()
    name,version,counts = training(folder)
    local = Local(counts)
    t1 = perf_counter_ns()
    reply = {"quant":q8,"exact":packet}[mode](local,name,version,first,second,query)
    t2 = perf_counter_ns()
    with Path(dest).open("xb") as f:
        f.write(reply)
    return dict(name=name,bytes=len(reply),query=sha(query),digest=sha(reply),
                prepare_ns=t1-t0,reply_ns=t2-t1)


if __name__=="__main__":
    sys.stdout.buffer.write(body(emit(*sys.argv[1:])))
