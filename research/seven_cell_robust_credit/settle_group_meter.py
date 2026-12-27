"""Paired fresh database replays with the same requests and resident payment process."""
from contextlib import closing
import json
import os
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now

from cache_tasks import Task,encoded,require
from fremont_evidence import WORDS,prefix
from fremont_reference import YEARS,amount,direct,question,source
from settle_group import Group
from settle_payer import initialise
from settle_resident import launch,read
from settle_split_check import digest,phase_audit
from settle_store import Store,install

ORDERS = {"rog":"SGGS","pocket":"GSSG"}


def cpu():
    totals = [resource.getrusage(who) for who in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN)]
    return round(sum(v.ru_utime+v.ru_stime for v in totals)*1e6)


def requests(folder,y):
    identities,tasks,_ = source(folder,y,"B")
    _,training = direct(folder,y,"A")
    plan,evidence,assignments = [],[],[]
    for i,raw in enumerate(tasks["B"]):
        flag = int(sum(amount(t)>20 for t in training[i])>=2)
        panel = []
        for j in range(10):
            t = raw[j//2]
            signal = flag if j%2==0 else 0
            action = WORDS[signal]
            head = prefix(identities,i,6+j)
            panel.append(head+action)
            evidence.append((head,action,int(signal==(amount(t)>20)),t[1],t[2]))
        plan.append(panel)
        assignments.append([None]*3+[Task(*t) for t in raw]+[None])
    return assignments,plan,evidence


def execute(kind,root,pin,plan):
    require(kind in ("S","G"),"order")
    cls = Group if kind=="G" else Store
    times = []
    replies = []
    with TemporaryDirectory(dir="/tmp",prefix="sb-") as scratch:
        address = str(Path(scratch)/"reader")
        t,c = now(),cpu()
        with launch(root,pin,address):
            with closing(cls(root,pin,lambda i,a:read(address,pin,i,a))) as scorer:
                for i,panel in enumerate(plan):
                    first = now()
                    if kind=="G":
                        bits,status = scorer.settle(i,panel)
                        require(status=="new","replayed group")
                    else:
                        outcomes = [scorer.score(10*i+j,v) for j,v in enumerate(panel)]
                        require(all(status=="new" for _,status in outcomes),"replayed item")
                        bits = [x[0] for x in outcomes]
                    times.append(now()-first)
                    replies.extend(bits)
        spent,load = now()-t,cpu()-c
    require(spent>=sum(times)>0 and load>0 and len(replies)==80,"timing")
    return replies,dict(wall_ns=spent,cpu_us=load,panels_ns=times)


def run(folder,work,host):
    require({p.name for p in folder.iterdir()}=={str(y)+p+".csv" for y in YEARS for p in "AB"},"inputs")
    require(len(os.sched_getaffinity(0))==1,"affinity")
    work.mkdir()
    inputs = {y:requests(folder,y) for y in YEARS}
    baseline,rounds = {},[]
    for index,kind in enumerate(ORDERS[host]):
        years = {}
        for y,(rows,plan,table) in inputs.items():
            location = work/f"{index}-{y}"
            label = f"fremont{y}"
            t = now()
            install(location,label,rows,"B",identify=question)
            db = location/"B"
            pin = json.loads((location/"assignment").read_bytes())["pins"]["B"]
            initialise(db,pin)
            preparation = now()-t
            reply,measure = execute(kind,db,pin,plan)
            after = now()
            require(reply==[v[2] for v in table],"scores")
            counts = phase_audit(db,label,pin,table)
            require(json.loads((db/"invocations").read_bytes())==counts[2],"read count")
            claim = dict(requests=digest(encoded(plan)),reply=digest(encoded(reply)),
                         seen=digest((db/"physical").read_bytes()),counts=counts,pin=pin)
            require(baseline.setdefault(y,claim)==claim,"changed evidence")
            measure.update(preparation_ns=preparation,audit_ns=now()-after)
            years[y] = measure
        rounds.append(dict(method=kind,years=years))
    return dict(host=host,proof=baseline,rounds=rounds)


if __name__=="__main__":
    os.umask(0o077)
    directory,workdir,name = sys.argv[1:]
    sys.stdout.buffer.write(encoded(run(Path(directory),Path(workdir),name)))
