"""Exercise the primary scheme over directed OS pipes. No caller can return an unobserved result."""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
import multiprocessing as mp
from time import perf_counter_ns

from ..policy import SIZE,MODES,EPOCHS
from ...directory.routing import need
from .panel import batches,source,receipt
from .topology import ALL,Scheme
from .worker import worker
from .run import HERE


def read(pipe):
    need(pipe.poll(120))
    return pipe.recv()


@contextmanager
def start():
    graph = Scheme("four").g
    ctx = mp.get_context("spawn")
    inbound,outbound = [{} for _ in ALL],[{} for _ in ALL]
    children,control = [],[]
    for i,neighbors in enumerate(graph):
        for j in neighbors:
            inbound[j][i],outbound[i][j] = ctx.Pipe(duplex=False)
    try:
        for i in ALL:
            parent,side = ctx.Pipe()
            p = ctx.Process(target=worker,args=(i,side,inbound[i],outbound[i]))
            p.start()
            children.append(p)
            control.append(parent)
            side.close()
        for pipes in inbound+outbound:
            for conn in pipes.values():
                conn.close()
        need([read(c) for c in control]==list(ALL))
        yield control
        for c in control:
            c.send(None)
        for p in children:
            p.join(30)
            need(p.exitcode==0)
    finally:
        for c in control:
            c.close()
        for p in children:
            if p.is_alive():
                p.terminate()
                p.join(5)


def group(items,field):
    r = Counter()
    for x in items:
        r.update(x[field])
    return r


def trial(ctrl,gates,rows,seed,e,mode,record):
    tasks,target = batches(rows,seed,e,mode)
    clock = perf_counter_ns()
    for i,c in enumerate(ctrl):
        c.send((e+1,gates[i],tasks[i]))
    receipts = [read(c) for c in ctrl]
    elapsed = dict(wall_ns=perf_counter_ns()-clock,workers_cpu_ns=sum(r["cpu_ns"] for r in receipts))
    verify = record["ledgers"][e-1][mode]
    actual = {}
    for i,x in enumerate(receipts):
        need(set(x["rows"])=={q for q,_ in tasks[i]} and not set(actual).intersection(x["rows"]))
        actual.update(x["rows"])
        for k in ("sent","received"):
            need(sum(x[k].values())==verify[k][i])
    need(actual==target and receipt(actual)==record["output_digests"][e-1])
    need(group(receipts,"sent")==group(receipts,"received")==verify["bytes"])
    need(group(receipts,"count")==verify["hops"])
    used = sum(r["used"] for r in receipts)
    blank = sum(r["delimiters"] for r in receipts)
    need(used==verify["used"] and blank==9*186)
    detail = dict(accepted=len(actual),directions=sum(r["logical"] for r in receipts),
                  requests=sum(r["requests"] for r in receipts),blank=blank,
                  bytes=verify["bytes"],frames=verify["hops"],used=used)
    return detail,elapsed


def audit(folder,model,repo):
    wall = perf_counter_ns()
    data = (HERE/"results.json").read_bytes()
    record = json.loads(data)
    seed,make = source(folder,model,repo)
    events,clock = [],[]
    setup = perf_counter_ns()
    with start() as ctrl:
        init = perf_counter_ns()-setup
        for e in range(1,EPOCHS):
            g,rows = make(e)
            cases,cost = {},{}
            for mode in MODES:
                cases[mode],cost[mode] = trial(ctrl,g,rows,seed,e,mode,record)
            events.append(cases)
            clock.append(cost)
            print("verified",e,flush=True)
    findings = {}
    for mode in MODES:
        values = [q[mode] for q in events]
        stats = {k:sum(x[k] for x in values) for k in ("requests","directions","accepted","blank","used")}
        stats.update(payload=sum(group(values,"bytes").values()),frames=sum(group(values,"frames").values()))
        profile = record["panels"][mode]
        need(stats["payload"]==profile["cases"]["short24"]["four"]["total"])
        need(stats["directions"]>=profile["logical_layout"])
        stats["logical_limit_met"] = stats["directions"]<=1579
        stats["pipe_bytes_with_prefix"] = stats["payload"]+4*(stats["frames"]+stats["blank"])
        stats["physical_plan_checks"] = profile["conditional_pass"]
        findings[mode] = stats
    return (dict(record=sha256(data).hexdigest(),workers=SIZE,results=findings,batches=events,
                 host_control_excluded=True,adoptions=0),
            dict(startup=init,wall=perf_counter_ns()-wall,batches=clock))


if __name__=="__main__":
    from ..train import args
    from ...replay import save
    f,m,r,o = args()
    data,times = audit(f,m,r)
    save(o/"live.json",data)
    save(o/"live_time.json",times)
    print(data["results"])
