"""Replay the exact captured traces, including second requests for unresolved scores."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from suffix_compact import (decode,encode,independent,refine,resolve,subset,weave)
from suffix_inputs import LANG,body,check,sha
from suffix_remote import Local,decode_request,training
from suffix_tail import packet,read,start
from suffix_gap import NativeGap
from suffix_tail_check import conclude


def split_actions(q,actions):
    rows = []
    ended = []
    check(len(q["rows"])==len(actions),"history count")
    for (idx,previous),y in zip(q["rows"],actions):
        check(0<=y<=29,"decision")
        h = [*previous,y]
        if y==29 or len(h)==8:
            ended.append([idx,h+[255]*(8-len(h))])
        else:
            rows.append([idx,h])
    return dict(q,step=q["step"]+1,rows=rows),ended


def verify_bounds(items,row,result):
    scales = [int.from_bytes(row[i:i+2],"little") for i in range(0,96,32)]
    e = min(scales)
    denom = items[0][1]*items[1][1]*items[2][1]
    factors = [a*(denom//b) for a,b,p in items]
    for y in range(30):
        value = sum(m*data[2][y] for m,data in zip(factors,items)) << (e+32)
        check(result[y]*denom<=value<(result[y]+result[-1])*denom,"enclosure")


def run(image,record,batch,challenge,oracle,*paths):
    engine = NativeGap(image)
    tracked = json.loads(Path(record).read_bytes())
    blob,other = read([batch,challenge])
    check(sha(blob)==tracked["batch"] and sha(other)==tracked["challenge"],"trace")
    head,rows = decode_request(blob)
    q,early = start(blob,read(paths[:3]),other,read(paths[3:6]))
    versions = head["states"]
    inputs = []
    for path,name,version in zip(paths[6:],LANG,versions):
        l,v,c = training(path)
        check(l==name and v==version,"model")
        inputs.append((Local(c),l,v))
    completed = []
    observations = []
    for step in tracked["steps"]:
        first = body(q)
        exact = [packet(m,l,v,blob,other,first) for m,l,v in inputs]
        check([sha(x) for x in exact]==[r["digest"] for r in step["received"]],"recorded packets")
        t0 = perf_counter_ns()
        small = [encode(p) for p in exact]
        blocks = weave(small,q,versions)
        t1 = perf_counter_ns()
        result = engine.decide(blocks,q["step"])
        t2 = perf_counter_ns()
        check(result==list(map(independent,blocks)),"HIA output")
        decoded = [decode(r)[1] for r in exact]
        for parts,row,one in zip(zip(*decoded),blocks,result):
            verify_bounds(parts,row,one)
        actions = [r[30] for r in result]
        choices = resolve(exact,q,versions)
        pending = [i for i,y in enumerate(actions) if y==30]
        check(all(y==30 or y==ref for y,ref in zip(actions,choices)),"early mismatch")
        follow_bytes = 0
        more = []
        if pending:
            query = refine(q,pending)
            more = [subset(p,q,pending) for p in exact]
            check(more==[packet(m,l,v,blob,other,body(query)) for m,l,v in inputs],"refined frame")
            follow_bytes = 3*len(body(query))
            for i,y in zip(pending,resolve(more,query,versions)):
                actions[i] = y
        check(actions==choices,"exact recovery")
        record = dict(step=q["step"],rows=len(actions),defer=len(pending),
                      query=3*len(first),direct=sum(map(len,small)),exact=sum(map(len,exact)),
                      follow=follow_bytes,extra=sum(map(len,more)),native_ns=t2-t1,
                      conversion_ns=t1-t0,compressed=[sha(p) for p in small],
                      refined=[sha(p) for p in more],peak=max(max(r[:30]) for r in result),
                      budget=max(r[-1] for r in result))
        observations.append(record)
        q,ended = split_actions(q,actions)
        completed.extend(ended)
    out = conclude(rows,early,completed)
    check(not q["rows"] and out==Path(oracle).read_bytes() and
          sha(body(completed))==tracked["decisions"],"end to end")
    total = {k:sum(x[k] for x in observations) for k in
             ("rows","defer","query","direct","exact","follow","extra","native_ns","conversion_ns")}
    total["old_bytes"] = total["query"]+total["exact"]
    total["new_bytes"] = total["query"]+total["direct"]+total["follow"]+total["extra"]
    return dict(image=engine.image,steps=observations,total=total,
                output=sha(out),confirmed=total["rows"]-total["defer"],errors=0)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:])))
