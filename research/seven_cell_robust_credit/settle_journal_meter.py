"""Matched grouped B replays with one independent resident provider in each arm."""
from contextlib import closing,contextmanager
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now

from cache_tasks import HERE,encoded,require
from fremont_reference import YEARS,question
from settle_group import Group
from settle_group_meter import cpu,requests
from settle_journal import Owner,prepare
from settle_payer import initialise
from settle_resident import launch,query,read
from settle_split_check import digest,phase_audit
from settle_store import install

THIS = HERE/"settle_journal_meter.py"
ORDERS = {"rog":"GJJG","pocket":"JGGJ"}


def provider(owner,address):
    count = 0
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(address)
        try:
            server.listen(4)
            server.settimeout(240)
            print("listening",flush=True)
            while True:
                client,_ = server.accept()
                with client,client.makefile("rwb") as stream:
                    client.settimeout(10)
                    raw = stream.readline(512)
                    command = json.loads(raw)
                    require(encoded(command)==raw and not stream.read(1),"input")
                    if command==[]:
                        stream.write(encoded(count))
                        stream.flush()
                        return
                    index,line = command
                    receipt = owner.call(index,line)
                    count += 1
                    try:
                        stream.write(encoded(receipt))
                        stream.flush()
                    except (BrokenPipeError,ConnectionResetError):
                        # The response was committed. The next connection starts a new request.
                        pass
        finally:
            os.unlink(address)


@contextmanager
def armed(folder,pin,address):
    require(len(os.fsencode(address))<108,"socket length")
    with subprocess.Popen([sys.executable,"-B","-S",THIS,"provide",folder,pin,address],
                          stdout=subprocess.PIPE) as proc:
        try:
            require(proc.stdout.readline()==b"listening\n","reader")
            yield address
            n = query(address,[])
            require(proc.wait(timeout=15)==0 and not proc.stdout.read(1),"reader exit")
            with (folder/"invocations").open("xb") as out:
                out.write(encoded(n))
        finally:
            if proc.poll() is None:
                proc.terminate()


def execute(kind,root,pin,plan):
    require(kind in ("G","J"),"order")
    times,replies = [],[]
    serve = armed if kind=="J" else launch
    with TemporaryDirectory(dir="/tmp",prefix="sj-") as scratch:
        address = str(Path(scratch)/"reader")
        t,c = now(),cpu()
        with serve(root,pin,address):
            with closing(Group(root,pin,lambda i,a:read(address,pin,i,a))) as scorer:
                for i,panel in enumerate(plan):
                    first = now()
                    bits,status = scorer.settle(i,panel)
                    require(status=="new","replayed group")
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
            if kind=="J":
                prepare(db,pin)
            preparation = now()-t
            reply,measure = execute(kind,db,pin,plan)
            after = now()
            require(reply==[v[2] for v in table],"scores")
            counts = phase_audit(db,label,pin,table)
            if kind=="J":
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
    if sys.argv[1]=="provide":
        with closing(Owner(Path(sys.argv[2]),sys.argv[3])) as owner:
            provider(owner,sys.argv[4])
            require(owner.repairs==0,"normal run")
    else:
        directory,workdir,name = sys.argv[1:]
        sys.stdout.buffer.write(encoded(run(Path(directory),Path(workdir),name)))
