"""Local client with seven interleaved conditions, separate teaching and external audit."""
import asyncio
from contextlib import ExitStack
from importlib.metadata import version
import json
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import perf_counter_ns as wall, process_time_ns as cpu

from host.native_cell.exercise import offline
from prefix import encoded
from stream_owner import require
from .. import cross
from ..market import service
from ..policy import teach
from .runner import Steps
from .gate import Gate

MAIN = ("fixed","hand","full","compact","guarded_hand","split","null")
WAIT = ("fixed","compact","hand")


def sample(side,mini):
    rows = cross.menus(side,mini)
    Random(20261227+side).shuffle(rows)
    return rows[:8 if mini else 64]


def verify(case,trace,oracle):
    order,log = trace
    sequence = (0,1,2) if order in ("S","-") else (0,2,1)
    answers = "".join(oracle(case[k]) for k in sequence)
    end = answers.find("Y")+1 or 3
    require(answers[:end]==log and (order=="-")== (end==1),"service answer")
    require(("Y" in answers)==("Y" in log),"coverage")


async def branch(root,side,config,fixed):
    mini = root=="--synthetic"
    tasks = sample(side,mini)
    times = {}
    t,c = wall(),cpu()
    api = None if mini else service(root)
    times["catalog"] = dict(ns=wall()-t,cpu_ns=cpu()-c)
    with ExitStack() as stack:
        gates = {mode:Gate(config,stack,compact=mode=="compact") for mode in ("full","compact")}
        require(gates["full"].reader.choice==gates["compact"].reader.choice,"same reader")
        choice = gates["full"].reader.choice
        t,c = wall(),cpu()
        oracle = cross.reference(root)
        prepared = {q:oracle(q) for case in tasks for q in case}
        times["oracle"] = dict(ns=wall()-t,cpu_ns=cpu()-c)

        def setup(kind,case,delay=0):
            table = fixed if kind=="fixed" else "DS"
            gate = (gates["full"] if kind=="full" else gates["compact"]
                    if kind in ("compact","guarded_hand","split") else None)
            private = prepared if kind=="null" else None
            return Steps(case,api,kind,table,gate,delay,private,approved=True)

        t,c = wall(),cpu()
        for kind in MAIN:
            log = await setup(kind,tasks[0]).run()
            verify(tasks[0],log,oracle)
        times["warm"] = dict(ns=wall()-t,cpu_ns=cpu()-c)

        async def repeat(kinds,n,delay):
            records = {k:[] for k in kinds}
            repetitions = 1 if mini else len(kinds)
            for iteration in range(repetitions):
                table = {}
                for kind in kinds[iteration:]+kinds[:iteration]:
                    traces,marks = [],{}
                    count,early = 0,0
                    t,c = wall(),cpu()
                    for i,case in enumerate(tasks[:n],start=1):
                        row = await setup(kind,case,delay).run()
                        traces.append(row)
                        count += len(row[1])
                        early += int("Y" in row[1][:2])
                        if i in (1,4,16,64) or i==n:
                            marks[str(i)] = dict(ns=wall()-t,cpu_ns=cpu()-c,requests=count,early=early)
                    records[kind].append(marks)
                    for case,row in zip(tasks[:n],traces,strict=True):
                        verify(case,row,oracle)
                    table[kind] = traces
                if kinds==MAIN:
                    require(table["full"] == table["compact"] == table["split"],"different learned use")
                    require(table["hand"] == table["guarded_hand"] == table["null"],"different hand use")
                if choice=="DS":
                    require(table["compact"]==table["hand"],"same action sequence")
            return records

        normal = await repeat(MAIN,len(tasks),0)
        waited = await repeat(WAIT,min(16,len(tasks)),0 if mini else 0.020)
        # Separate, unpriced controls on the first sampled unsuccessful response.
        example = next(case for case in tasks if oracle(case[0])!="Y")
        def revoke_user(step):
            step.approved = False
        denied = setup("compact",example)
        denied.after = revoke_user
        require(await denied.run()=="denied" and denied.log==oracle(example[0]),"no further tool")
        initial = setup("compact",example)
        initial.approved = False
        try:
            await initial.run()
        except ValueError:
            require(not initial.log,"unapproved activity")
        else:
            raise AssertionError("missing admission control")
        # Revoke through a different owner; neither reader may keep the old table.
        withdrawn = setup("compact",example)
        withdrawn.after = lambda _:gates["full"].reader.revoke()
        applied = await withdrawn.run()
        verify(example,applied,oracle)
        require(applied[0]=="S" and gates["compact"].usage["fallback"]==1
                and not gates["compact"].cache,"stale table")
        require(await withdrawn.run()=="duplicate" and applied[1]==withdrawn.log,"duplicate terminal")
        slow = await setup("full",example).run()
        require(slow==applied and gates["full"].usage["fallback"]==1,"authority disagreement")
        return dict(side=side,normal=normal,waited=waited,fixed=fixed,learned=choice,times=times,
                    gate={k:dict(start=v.start,usage=v.usage) for k,v in gates.items()},
                    controls=dict(first_denied=True,stopped_after_one=True,no_stale_read=True,duplicate=True))


async def train(root,worker,source):
    with TemporaryDirectory(prefix="public-flight-lag-") as wd,ExitStack() as stack:
        config,training,_ = await teach(root,source,wd,worker,stack)
        start = wall()
        data = cross.ticket(config)
        command = [sys.executable,"-B","-m",__package__+".study","client",root,str(1-source),
                   training["fixed"]]
        proc = subprocess.run(command,input=data,stdout=subprocess.PIPE,timeout=540,check=True)
        report = json.loads(proc.stdout)
        require(report["learned"]==training["actions"],"learner and consumer")
        return dict(training=training,client=report,client_ns=wall()-start,
                    ticket=len(data),audit_return=len(proc.stdout))


async def run(root,worker):
    start=wall()
    with cross.using(True):
        folds=[await train(root,worker,k) for k in (0,1)]
    return dict(folds=folds,wall_ns=wall()-start)


if __name__=="__main__":
    require(version("openai-agents")=="0.28.0","tested SDK")
    if sys.argv[1]=="fit":
        gettempdir()
        with offline():
            data = asyncio.run(run(sys.argv[2],sys.argv[3]))
    else:
        with offline(), cross.using(False):
            config = cross.unpack(sys.stdin.buffer.read())
            data = asyncio.run(branch(sys.argv[2],int(sys.argv[3]),config,sys.argv[4]))
    sys.stdout.buffer.write(encoded(data))
