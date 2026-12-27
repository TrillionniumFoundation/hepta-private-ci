"""Queue arrivals are available at time zero. Never use audit data for dispatch."""
from collections import Counter
from statistics import median
from time import process_time_ns,perf_counter_ns
from pathlib import Path
import sys,json,subprocess
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_compose_state.simulator import env
from ..direct_compose_schema.codec import Codec
from ..direct_compose_exit.force import Controller
from ..direct_compose_needed.replay import ordering
from ..direct_compose_loop.parent import prepare
from ..direct_compose_loop.worker import reply
from ..direct_compose_loop.wire import connection,difference,BEGIN,END,ACK,FIN,GET,DECISION
from ..direct_compose_wave.planner import Task,reference,OPEN
from ..direct_compose_wave.wire import Counted
from .compact import schedule,Context,FORMATS


ARMS = tuple((mode,fmt) for mode in ("raw","zlib") for fmt in FORMATS)


def quantiles(values):
    values = sorted(values)
    return [median(values),values[(95*len(values)-1)//100],values[-1]]


def queue(peers,ctrl,order,codec,mode,fmt,n):
    width = 32
    check((mode,fmt) in ARMS and 1<=n<=DECISION,"queue")
    groups = []
    admission,complete = [],[]
    steps = 0
    start,cpu = perf_counter_ns(),process_time_ns()
    contexts = [Context(fmt,n) for _ in peers]
    for first in range(0,n,width):
        t = perf_counter_ns()
        tasks = [Task(k,ctrl,order) for k in range(first,min(first+width,n))]
        stamps,waves = schedule(tasks,peers,codec,mode,contexts)
        steps += waves
        for task in tasks:
            groups.append((task.events,task.answer))
            admission.append(t-start)
            complete.append(stamps[task.index]-start)
    for context in contexts:
        context.close()
    wall,used = perf_counter_ns()-start,process_time_ns()-cpu
    released = []
    for v in complete:
        released.append(max(v,released[-1] if released else 0))
    waits = [a-b for a,b in zip(released,complete,strict=True)]
    metrics = dict(escapes=sum(c.escapes for c in contexts),wall_ns=wall,cpu_ns=used,steps=steps,groups_per_sec=10**9*n//wall,
                   delayed=sum(v>0 for v in waits),order_wait_ns=quantiles(waits),
                   ready_ns=quantiles(complete),ordered_ns=quantiles(released),
                   window_ns=quantiles([x-y for x,y in zip(complete,admission,strict=True)]),
                   window_ordered_ns=quantiles([x-y for x,y in zip(released,admission,strict=True)]))
    return groups,metrics


def batch(peers,ctrl,order,codec,mode,fmt,audit,expected):
    t = perf_counter_ns()
    for peer in peers:
        peer.send(bytes([BEGIN,int(mode=="zlib")+2*FORMATS.index(fmt)]))
    check(all(p.code()==ACK for p in peers),"ready")
    before = [p.counts() for p in peers]
    sent = sum(p.sends for p in peers)
    groups,row = queue(peers,ctrl,order,codec,mode,fmt,len(audit))
    pairs = [difference(a,p.counts()) for a,p in zip(before,peers,strict=True)]
    sends = sum(p.sends for p in peers)-sent
    for p in peers:
        p.message(END)
    check(all(p.code()==END for p in peers),"completion")
    row["enclosed_ns"] = perf_counter_ns()-t
    ledger = Counter()
    for (events,result),(wanted,outcome,bill) in zip(groups,audit,strict=True):
        check(events==wanted and result==outcome,"serial trace")
        ledger.update(bill)
        for j,data in enumerate(v for _,k,v in events if k==OPEN):
            ledger[f"activation_{j+1}"] += 1
            ledger[f"response_{j+1}"] += len(data)
    calls,frames = ledger["dispatch"],ledger["state_queries"]
    extra = {"indexed":2*(calls+frames)+sends,"count":sends,"phase":row["escapes"]}[fmt]
    check(sum(pair[0] for pair in pairs)==2*(calls+frames)+extra,"commands")
    size = sum(map(sum,pairs))
    check(size==expected+extra,"wire")
    row.update(pairs=pairs,application=size,commands=sends,extra=extra,ledger=ledger)
    return row


def benchmark(archive,d,arrays,codec,old,order,audit,comparison):
    peers,workers = [],[]
    start = perf_counter_ns()
    setup = 0
    stamps = []
    try:
        for slot,items in enumerate(arrays):
            mark = perf_counter_ns()
            local,remote = connection("tcp")
            setup += perf_counter_ns()-mark
            peer = Counted(local)
            peers.append(peer)
            with remote:
                argv = [sys.executable,"-B","-m",__package__+".worker",str(remote.fileno()),
                        str(Path(archive).resolve()),d,str(slot)]
                p = subprocess.Popen(argv,pass_fds=(remote.fileno(),),stdin=subprocess.PIPE,stdout=subprocess.PIPE)
                workers.append(p)
            body = encoded(items)
            p.stdin.write(body)
            p.stdin.close()
            stamps.append(len(body))
            peer.send(bytes([3,slot,int(d=="retail"),0]))
        check(all(p.code()==ACK for p in peers),"bootstrap")
        ready = perf_counter_ns()-start
        t = perf_counter_ns()
        ctrl = Controller(old)
        build = perf_counter_ns()-t
        runs = []
        for rep in range(-1,5):
            n = (rep+1)%len(ARMS)
            for mode,fmt in ARMS[n:]+ARMS[:n]:
                expected = comparison["fixed"]+comparison["modes"][mode]["frames"]["payload"]
                row = batch(peers,ctrl,order,codec,mode,fmt,audit,expected)
                row.update(mode=mode,fmt=fmt,rep=rep)
                runs.append(row)
        stop = perf_counter_ns()
        for p in peers:
            p.message(FIN)
        check(all(p.code()==FIN for p in peers),"termination")
        reports = []
        for slot,p in enumerate(workers):
            payload = p.stdout.read()
            check(p.wait(timeout=30)==0,"worker")
            data = json.loads(payload)
            check(data["opening"]["bootstrap"]==stamps[slot],"bootstrap size")
            check(data["total"]==list(reversed(peers[slot].counts())),"connection bytes")
            check(len(data["blocks"])==len(runs),"repetitions")
            data["telemetry"] = len(payload)
            reports.append(data)
        shutdown = perf_counter_ns()-stop
        for k,row in enumerate(runs):
            jobs = [r["blocks"][k] for r in reports]
            check([job["counts"][::-1] for job in jobs]==row["pairs"],"directions")
            for name,field in (("calls","dispatch"),("frames","state_queries"),
                               ("receipts","state_queries"),("writes","writes")):
                check(sum(job[name] for job in jobs)==row["ledger"][field],"worker ledger")
            check(sum(job["escapes"] for job in jobs)==row["escapes"],"escape tally")
            row["worker_reads"] = sum(job["reads"] for job in jobs)
            row["workers_ns"] = [job["cpu_ns"] for job in jobs]
            row["service_ns"] = sum(job["service_ns"] for job in jobs)
            row["encode_ns"] = sum(job["encode_ns"] for job in jobs)
            row["responses"] = sum(job["sends"] for job in jobs)
        return dict(startup_ns=ready,build_ns=build,socket_ns=setup,shutdown_ns=shutdown,bootstrap=stamps,
                    telemetry=[r["telemetry"] for r in reports],opening=[r["opening"] for r in reports],
                    setup_bytes=15,shutdown_bytes=6,barrier_bytes=15,connections=[s.counts() for s in peers],runs=runs)
    finally:
        for peer in peers:
            peer.peer.close()
        for p in workers:
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=20)
            if p.stdout:
                p.stdout.close()


def profile(archive,d,old,plans,comparison):
    begin = perf_counter_ns()
    arrays = prepare(archive,d)
    prep = perf_counter_ns()-begin
    t = perf_counter_ns()
    engine = env(archive,d)
    codec = Codec()
    order = ordering(plans["rules"]["state_normal"]["optimum"],old["order"],"fixed")
    ctrl = Controller(old)
    audit = [reference(ctrl,order,tuple(reply(engine,v) for v in group))
             for group in zip(*arrays,strict=True)]
    ref = perf_counter_ns()-t
    data = benchmark(archive,d,arrays,codec,old,order,audit,comparison)
    data.update(prep_ns=prep,audit_ns=ref)
    return data
