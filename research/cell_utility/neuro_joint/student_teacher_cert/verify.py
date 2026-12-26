"""Measure all six levels independently before simulating fixed, sender-adaptive and retry charges."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from . import native as n, sources as s
from prefix import Q,root

c,a,check=n.c,s.a,n.check
FILES=("native.py","check.hepta","verify.py","test_native.py","sources.json","oracle.py",
       "../student_teacher_evidence/engine.py","../student_teacher_sharing/native.py",
       "../student_teacher_sharing/selection.json","../../transfer_domain/exact.py")


def identity():
    return {name:sha256((c.HERE/name).read_bytes()).hexdigest() for name in FILES}


def timed(cost,arm,fn,*args):
    stamp=a.tick()
    value=fn(*args)
    cost.setdefault(arm,Counter()).update(a.elapsed(stamp))
    return value


def direct(h,b):
    return tuple(np.rint(np.linalg.solve(h,b)*Q).astype(np.int64).tolist())


def attempt(device,ctx,q,f,p,cost):
    raw=timed(cost,"encode",c.encode,q,f,p)
    frame=timed(cost,"decode_and_frame",c.local,ctx,raw)
    check(len(raw)==c.size(p))
    result=timed(cost,"native",n.verify,device,frame)
    other=timed(cost,"integer",c.status,frame)
    check(result==other)
    return result,raw,frame


def bill(successes):
    # The sender either makes a single fixed submission, prechecks levels or retries them.
    # One byte acknowledges each delivery, including rejection. No transport envelope is priced.
    totals={}
    for plan in (*map(str,c.LEVELS),"sender","retry"):
        counts=Counter()
        for accepted in successes:
            if plan in ("sender","retry"):
                stop=next((j for j,x in enumerate(accepted) if x),None)
                attempts=c.LEVELS if stop is None else c.LEVELS[:stop+1]
                arrivals=(attempts[-1],) if plan=="sender" else attempts
                counts["sender_checks"]+=len(attempts) if plan=="sender" else 0
                counts["fallback"]+=int(stop is None)
            else:
                attempts=arrivals=(int(plan),)
                counts["fallback"]+=int(not accepted[c.LEVELS.index(int(plan))])
            counts["generations"]+=len(attempts)
            counts["deliveries"]+=len(arrivals)
            counts["tx"]+=sum(map(c.size,arrivals))
            counts["ack"]+=len(arrivals)
        counts["local_frame_bytes"]=counts["deliveries"]*c.LOCAL.size
        counts["response_bytes"]=counts["deliveries"]
        counts["tx_and_ack"]=counts["tx"]+counts["ack"]
        totals[plan]=dict(counts)
    return totals


def measure(device,records):
    unique,order,tags=records
    base_cost={}
    by_level={p:Counter() for p in c.LEVELS}
    costs={p:{} for p in c.LEVELS}
    batch={tag:Counter() for tag in ("base","swap","withdraw")}
    statuses=[]
    changed=Counter()
    successes=[]
    messages=sha256()
    for key,tag in zip(order,tags,strict=True):
        h,b,context,q=unique[key]
        hv=np.asarray(h,dtype=np.int64)
        bv=np.asarray(b,dtype=np.int64)
        check(timed(base_cost,"direct",direct,hv,bv)==q)
        result=[]
        for p in c.LEVELS:
            cost=costs[p]
            f=timed(cost,"generate",c.generate,hv,bv,q,p)
            code,raw,frame=attempt(device,context,q,f,p,cost)
            messages.update(raw)
            margin,total=timed(cost,"proof",c.proof,h,b,q,f,p)
            check((code==0)==(margin>0 and total<4*margin*margin))
            by_level[p][code]+=1
            result.append(code)
            if p==c.LEVELS[-1]:
                for sign in (-1,1):
                    wrong=(*q[:-1],q[-1]+sign)
                    fake=c.local(context,c.encode(wrong,f,p))
                    status=n.verify(device,fake)
                    check(status and status==c.status(fake))
                    changed[status]+=1
        first=next((p for p,v in zip(c.LEVELS,result,strict=True) if v==0),0)
        batch[tag][first]+=1
        statuses.append(result)
        successes.append([v==0 for v in result])
    payments=bill(successes)
    check(sum(changed.values())==2*len(order))
    return dict(levels=by_level,bytes={p:c.size(p) for p in c.LEVELS},first=batch,
                expected_bills=payments,changed_last=changed,
                nonmonotone=sum(any(u and not v for u,v in zip(row,row[1:])) for row in successes),
                statuses=root(statuses),messages=messages.hexdigest(),events=len(order)),dict(
                baseline=base_cost,levels=costs)


def run(chain,hepta,compiler,repo):
    start=a.tick()
    files=identity()
    data,setup=s.load(repo)
    stamp=a.tick()
    with n.kernel(chain,hepta,compiler) as device:
        build=a.elapsed(stamp)
        boundary=n.exercise(device)
        stamp=a.tick()
        summary,clock=measure(device,data)
        replay=a.elapsed(stamp)
        tool=device.info
    check(files==identity())
    return dict(files=files,boundary=boundary,kernel=tool,**summary),dict(reconstruct=setup,
               compile=build,replay=replay,stages=clock,total=a.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==6)
    s.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
