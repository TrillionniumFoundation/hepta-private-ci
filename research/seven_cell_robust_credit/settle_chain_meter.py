"""Matched grouped B replays with one independent resident provider in each arm."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now

from cache_tasks import encoded,require
from fremont_reference import YEARS,question
from settle_group import Group
from settle_group_meter import cpu,requests
from settle_journal import prepare
from settle_chain import First
from settle_chain_socket import armed,query
from settle_payer import initialise
from settle_resident import launch,read
from settle_split_check import digest,phase_audit
from settle_store import install

ORDERS = {"rog":"GKKG","pocket":"KGGK"}


def execute(kind,root,pin,plan):
    require(kind in ("G","K"),"order")
    times,replies = [],[]
    serve = armed if kind=="K" else launch
    with TemporaryDirectory(dir="/tmp",prefix="sj-") as scratch:
        address = str(Path(scratch)/"reader")
        t,c = now(),cpu()
        with serve(root,pin,address):
            reader = (First(pin,lambda i,a:query(address,[i,a])) if kind=="K"
                      else lambda i,a:read(address,pin,i,a))
            with closing(Group(root,pin,reader)) as scorer:
                for i,panel in enumerate(plan):
                    first = now()
                    bits,status = scorer.settle(i,panel)
                    require(status=="new" and (kind=="G" or not reader.queue),"panel")
                    times.append(now()-first)
                    replies.extend(bits)
        spent,load = now()-t,cpu()-c
    require(spent>=sum(times)>0 and load>0 and len(replies)==80,"timing")
    return replies,dict(wall_ns=spent,cpu_us=load,panels_ns=times)


def run(folder,work,host):
    require(all((folder/(str(y)+p+".csv")).is_file() for y in YEARS for p in "AB"),"inputs")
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
            if kind=="K":
                prepare(db,pin)
            preparation = now()-t
            reply,measure = execute(kind,db,pin,plan)
            after = now()
            require(reply==[v[2] for v in table],"scores")
            counts = phase_audit(db,label,pin,table)
            if kind=="K":
                with closing(sqlite3.connect((db/"debits").resolve().as_uri()+"?mode=ro",uri=True)) as con:
                    require(con.execute("SELECT * FROM permission").fetchall()==[],"pending read")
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
