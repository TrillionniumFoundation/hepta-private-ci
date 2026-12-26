"""Count explicit application frames. Check the full index against a six-process execution."""
from collections import Counter
import json
import multiprocessing as mp
from pathlib import Path
from time import perf_counter_ns,process_time_ns

from .routing import (ACK,REQ,FIRST,FULL,Directory,EMPTY,encode,entry,need,request,resolve,
                      serve,worker)

HERE = Path(__file__).parent


def now():
    return perf_counter_ns(),process_time_ns()


def elapsed(start):
    wall,cpu = now()
    return dict(wall_ns=wall-start[0],parent_cpu_ns=cpu-start[1])


def parallel(queries,plans,expected,gates,n=6):
    ctx = mp.get_context("spawn")
    children = []
    pipes = []
    clocks = {}
    t = now()
    used = Counter()
    total = 0
    try:
        for slot in range(n):
            subset = {i:(1,g) for i,g in enumerate(gates) if i%n==slot}
            master,slave = ctx.Pipe()
            proc = ctx.Process(target=worker,args=(slave,subset))
            proc.start()
            slave.close()
            pipes.append(master)
            children.append(proc)
        for pipe in pipes:
            need(pipe.poll(120) and pipe.recv_bytes()==b"ready")
        clocks["launch"] = elapsed(t)
        t = now()
        for q,((i,_,text,_),peers,hits) in enumerate(zip(queries,plans,expected,strict=True)):
            if not peers:
                need(not hits.keys()-{i})
                continue
            body = text.encode()
            for j in peers:
                b = request(q,i,j,1,body)
                pipes[j%n].send_bytes(b)
                used[j%n] += 1
                total += len(b)
            frames = []
            for j in reversed(peers):
                channel = pipes[j%n]
                need(channel.poll(60))
                frames.append(channel.recv_bytes())
            total += sum(map(len,frames))
            got = resolve(q,i,dict.fromkeys(peers,1),frames)
            need(got=={k:v for k,v in hits.items() if i!=k})
        clocks["requests"] = elapsed(t)
    finally:
        t = now()
        for pipe in pipes:
            try:
                pipe.send_bytes(b"")
            except (OSError,EOFError):
                pass
            pipe.close()
        for proc in children:
            proc.join(10)
            if proc.is_alive():
                proc.terminate()
                proc.join()
        clocks["stop"] = elapsed(t)
    need(all(p.exitcode==0 for p in children) and len(used)==n)
    return dict(processes=n,bytes=total,requests=[used[k] for k in range(n)],ready_bytes=5*n),clocks


def study(queries,gates):
    from .panel import evidence
    old = json.loads((HERE/"panel.json").read_bytes())
    scope = {i:1 for i in range(len(gates))}
    prepared = {i:(1,g) for i,g in enumerate(gates)}
    summaries,clock = {},{}
    full = None
    size = {}
    for mode,label in ((FIRST,"first"),(FULL,"full")):
        t = now()
        updates = [encode(mode,i,1,g) for i,g in enumerate(gates)]
        directory = Directory(mode,updates)
        times = dict(build=elapsed(t))
        distribution = sum(map(len,updates))*(len(gates)-1)
        base = total = expected = 0
        recoup = None
        routes,plans = [],[]
        t = now()
        for q,(i,_,text,_) in enumerate(queries):
            peers = sorted(directory.peers(i,text,scope))
            plans.append(peers)
            body = text.encode()
            per = REQ.size+len(body)+ACK.size
            base += (len(scope)-1)*per
            expected += len(peers)*per
            if recoup is None and distribution+expected<=base:
                recoup = q+1
        times["directory"] = elapsed(t)
        t = now()
        for q,((i,_,text,_),peers) in enumerate(zip(queries,plans,strict=True)):
            frames = []
            body = text.encode()
            for j in peers:
                req = request(q,i,j,1,body)
                frames.append(serve(req,prepared))
                total += len(req)+len(frames[-1])
            got = resolve(q,i,dict.fromkeys(peers,1),reversed(frames))
            home = entry(gates[i],i,text)
            if home!=EMPTY:
                got[i] = home
            routes.append(got)
        times["apply"] = elapsed(t)
        need(expected==total and evidence(queries,routes)==old)
        totals = [len(row) for row in plans]
        size[label] = total+distribution
        summaries[label] = dict(publish=distribution,per_copy=sum(map(len,updates)),bytes=total,
            break_even=recoup,direct_requests=sum(totals),local_only=totals.count(0),max_remote=max(totals),
            charged=size[label],saved=base-size[label],counts=dict(Counter(totals)))
        clock[label] = times
        if mode==FULL:
            full = plans,routes
    peer,timer = parallel(queries,*full,gates)
    need(peer["bytes"]==summaries["full"]["bytes"])
    clock["peer"] = timer
    return dict(checked=len(queries),banks=len(gates),matches=old["digest"],modes=summaries,
        broadcast=dict(bytes=base,requests=len(queries)*(len(gates)-1)),peer=peer),clock


if __name__=="__main__":
    from .panel import dataset,args
    from ..replay import save
    f,m,r,o = args()
    result,clock = study(*dataset(f,m,r))
    save(o/"results.json",result)
    save(o/"time.json",clock)
    print(result["peer"])
