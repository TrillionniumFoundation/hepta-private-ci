"""Fit, send an approved local reader grant, run in a fresh client, and check after service."""
import asyncio
from collections import Counter
from contextlib import ExitStack
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import perf_counter_ns as wall, process_time_ns as cpu

from host.native_cell.exercise import offline
from prefix import encoded
from stream_owner import require
from .agent import run_panel
from .policy import teach, Advisor


def child(module,args,data):
    t = wall()
    packet = encoded(data)
    proc = subprocess.run([sys.executable,"-B","-m",__package__+module,*map(str,args)],
                          input=packet,stdout=subprocess.PIPE,check=True,timeout=420)
    return json.loads(proc.stdout),dict(sent=len(packet),received=len(proc.stdout),ns=wall()-t)


async def client(directory,side,config):
    records,history = {},{}
    with ExitStack() as stack:
        t,c = wall(),cpu()
        advisor = Advisor(config,stack)
        startup = dict(ns=wall()-t,cpu_ns=cpu()-c,
                       work={k:m.work for k,(m,_,_) in advisor.snapshot.items()})
        for table in ("SS","DD","DS","SD","student","withdraw"):
            fallback = table=="withdraw"
            router = advisor if table=="student" or fallback else lambda g,i:table["EP".index(g)]
            start = advisor.usage.copy()
            row,events = await run_panel(directory,side,router,approved=True,
                                         revoke=advisor.revoke if fallback else None)
            row["usage"] = dict(advisor.usage-start)
            records[table],history[table] = row,events
        require(history["student"] == history[advisor.choice],"application mismatch")
        require(history["withdraw"] == history["SS"],"no fallback or repeated first probe")
        require(records["withdraw"]["usage"]["fallback"] == records["withdraw"]["tasks"]["miss"],
                "old model reused")
        require(records["student"]["usage"]["selected"] == records["student"]["tasks"]["miss"],
                "consumer did not advise")
        audit,wire = child(".audit",(directory,side),history)
        for key,item in records.items():
            actual = audit["checked"][key]
            require(actual["valid"] == item["tasks"]["tasks"] and actual["found"] == item["tasks"]["found"]
                    and actual["calls"] == item["wire"]["service"]["requests"]
                    and actual["early"] == item["tasks"]["early"], "independent recheck")
    return dict(startup=startup,results=records,choice=advisor.choice,audit=audit,audit_wire=wire)


async def experiment(directory,worker,train):
    side = 1-train
    with TemporaryDirectory(prefix="flight-flex-") as temp, ExitStack() as stack:
        lease,training,events = await teach(directory,train,temp,worker,stack)
        response,pipe = child(".study",("client",directory,side),lease)
        require(response["choice"] == training["actions"],"ordinary and native actions disagree")
        audit,control = child(".audit",(directory,train),{"training":events})
        require(audit["checked"]["training"]["calls"] == training["wire"]["service"]["requests"],
                "audit training")
        return dict(training=training,service=response,reader_pipe=pipe,training_audit=audit,
                    training_check=control,source=train)


async def study(directory,worker):
    begin = wall()
    results = [await experiment(directory,worker,train) for train in (0,1)]
    return dict(folds=results,ns=wall()-begin,sdk=version("openai-agents"))


if __name__ == "__main__":
    require(version("openai-agents")=="0.28.0","pinned SDK")
    if sys.argv[1] != "client":
        gettempdir()
    with offline():
        if sys.argv[1]=="client":
            result = asyncio.run(client(sys.argv[2],int(sys.argv[3]),json.load(sys.stdin)))
        else:
            result = asyncio.run(study(*sys.argv[1:]))
    sys.stdout.buffer.write(encoded(result))
