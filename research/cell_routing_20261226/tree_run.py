"""Complement messages on real local pipes with unmodified fourth-round frames."""
import json
import multiprocessing as mp
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

import numpy as np

from compact import development, identity, moments
from count_gate import kernel
from native_residual import PINS
from peer_frames import bind, digest, model, Replica
from peer_run import count, sources, transact
from prefix import DOMAINS, HERE, require
from tree_search import members, optimize, price, validate


def receive(conn):
    if not conn.poll(20):
        raise ValueError("timeout")
    try:
        return conn.recv_bytes(24000)
    except EOFError as exc:
        raise ValueError("disconnected") from exc


def exchange(spec,rank,parent,ports,local):
    children,masks,_ = validate(parent)
    require(spec.full==masks[0] and len(spec.sizes)==len(parent),"membership")
    state = Replica(spec,rank,local)
    outgoing = []
    subtrees = {}

    def add(target,mask):
        frame = receive(ports[target])
        part = spec.decode(frame,1,mask)
        require(state.receive(mask,frame) and not state.receive(mask,frame),"repeat")
        return part

    def send(target,mask,m):
        frame = spec.encode(1,mask,m)
        ports[target].send_bytes(frame)
        outgoing.append(len(frame))

    for c in children[rank]:
        subtrees[c] = add(c,masks[c])
    require(state.mask==masks[rank],"partial tree")
    if rank!=0:
        send(parent[rank],masks[rank],state.m)
        add(parent[rank],spec.full^masks[rank])
    full = state.finish()
    for c in children[rank]:
        send(c,spec.full^masks[c],state.m-subtrees[c])
    return full,outgoing


def work(rank,spec,shard,library,path,parent,ports,control):
    fn = kernel(library,"f0")
    require((shard.group % len(spec.sizes)==rank).all(),"assignment")
    control.send_bytes(b"ready")
    require(control.recv_bytes()==b"go","start")
    t0 = clock()
    local = sources(shard,lambda d:count(fn,d))
    t1 = clock()
    full,sizes = exchange(spec,rank,parent,ports,local)
    t2 = clock()
    for conn in ports.values():
        conn.close()
    after,before = transact(path,spec,full)
    times = [t0,t1,t2,clock()]
    control.send_bytes(json.dumps([sizes,times,after,before]).encode())
    control.close()


def launch(data,spec,parent,library,reference):
    t0 = clock()
    n = len(parent)
    ctx = mp.get_context("spawn")
    ports = [{} for _ in parent]
    for i,j in enumerate(parent[1:],1):
        ports[i][j], ports[j][i] = ctx.Pipe()
    workers, controls = [],[]
    with TemporaryDirectory() as tmp:
        try:
            for i in range(n):
                a,b = ctx.Pipe()
                args = (i,spec,data.subset(data.group%n==i),library,Path(tmp)/str(i),
                        parent,ports[i],b)
                proc = ctx.Process(target=work,args=args)
                proc.start()
                workers.append(proc)
                controls.append(a)
                b.close()
                for c in ports[i].values():
                    c.close()
            for c in controls:
                require(c.poll(45) and c.recv_bytes()==b"ready","startup")
            t1 = clock()
            for c in controls:
                c.send_bytes(b"go")
            results = []
            for c in controls:
                require(c.poll(45),"completion")
                results.append(json.loads(c.recv_bytes()))
            for p in workers:
                p.join(15)
                require(p.exitcode==0,"peer failed")
        finally:
            for c in controls:
                c.close()
            for p in workers:
                if p.is_alive():
                    p.terminate()
                    p.join()
    done = clock()
    require(all(after==reference["direct"] and old==reference["prior"]
                for _,_,after,old in results),"lock")
    times = [r[1] for r in results]
    wall = max(v[-1] for v in times)-min(v[0] for v in times)
    traffic = [r[0] for r in results]
    return dict(parent=parent,frames=traffic,wall_ns=wall,spawn_ns=t1-t0,
                coordination_exit_ns=done-t1-wall,verified=len(results),
                by_stage_ns=[[t-s for s,t in zip(ticks,ticks[1:])] for ticks in times])


def table(data,spec):
    parts = [sources(data.subset(data.group%len(spec.sizes)==i),
                     lambda b:moments(b.x,b.y,b.actions)) for i in range(len(spec.sizes))]
    sizes = {}
    for mask in range(1,spec.full):
        m = sum(parts[j] for j in members(mask))
        sizes[mask] = len(spec.encode(1,mask,m))
    return sizes,model(sum(parts))


def study(root,d,lib,old):
    selected,data,_ = development(root,d)
    ref = old[d]["reference"]
    profile = identity(d,selected)
    spec = bind(data,8,profile)
    require(profile==old[d]["profile"],"profile")
    t0 = clock()
    sizes,full = table(data,spec)
    t1 = clock()
    require(full==ref["direct"],"counts")
    best,states = optimize(8,sizes,3)
    unconstrained,_ = optimize(8,sizes,7)
    t2 = clock()
    variants = {"star":[-1]+[0]*7,"binary":[-1,0,0,1,1,2,2,3],"degree3":best}
    report = {"bytes_by_subset":[sizes[i] for i in range(1,255)],
              "price_table_ns":t1-t0, "optimization_ns":t2-t1,"dp":states,
              "unrestricted_lower_bound":price(unconstrained,sizes),
              "prior_recursive":old[d]["runs"][-1]["wire_bytes"],"runs":{}}
    for name,parent in variants.items():
        estimate = price(parent,sizes)
        output = launch(data,spec,parent,lib,ref)
        require(list(map(sum,output["frames"]))==estimate["sent"] and
                sum(map(len,output["frames"]))==estimate["messages"],"metering")
        report["runs"][name] = {**output,**estimate}
        print(d,name,estimate["total"],estimate["maximum"],estimate["depth"],
              output["wall_ns"],file=sys.stderr,flush=True)
    return report


def main(root,chain,upstream,boot,checkout):
    probe = checkout/"hia_residual_probe.py"
    require(digest(probe.read_bytes())==PINS[probe.name],"loader")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as loader
    _,exe,_ = loader.pinned_source(chain,upstream,boot/"native-compiler")
    panel = (HERE/"peer_first.json").read_bytes()
    require(digest(panel)=="d199c1736e9ea31cc31bd4521201daaa2530c79006263c25b48017e4fdc6e195",
            "original comparison")
    old = json.loads(panel)
    record = {"code":{f:digest((HERE/f).read_bytes()) for f in
                       ("tree_run.py","tree_search.py","peer_run.py","peer_frames.py")}}
    with TemporaryDirectory() as tmp:
        lib,build = loader.build_kernel((HERE/"sparse_counts.hepta").read_bytes(),exe,Path(tmp))
        require(build == old["build"],"changed native build")
        for d in DOMAINS:
            record[d] = study(root,d,lib,old)
    print(json.dumps(record,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
