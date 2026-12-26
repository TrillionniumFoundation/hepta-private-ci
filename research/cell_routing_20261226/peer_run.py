"""Recursive doubling with actual byte messages, native per-shard HIA and local recovery."""
import ctypes as ct
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
import zlib

import numpy as np

from compact import D, development, identity, moments
from count_gate import kernel, pack
from evaluate_compact import locked
from native_residual import PINS
from peer_frames import bind, digest, Ledger, model, Replica
from prefix import DOMAINS, HERE, require


def count(fn,data):
    n = len(data.y)
    m = np.zeros((data.actions+D,D),dtype="<i8")
    for lo in range(0,n,8192):
        sl = slice(lo,lo+8192)
        buf = pack(data.x[sl],data.y[sl],data.actions)
        out = ct.create_string_buffer(2*m.size)
        temp = ct.create_string_buffer(32)
        require(fn(buf,len(buf),out,len(out),temp,len(temp))==0,"native")
        m += np.frombuffer(out.raw,"<u2").reshape(m.shape)
    return m


def sources(data,fn):
    return np.stack([fn(data.subset(data.teacher==k)) for k in range(3)])


def transact(db_path,spec,full):
    ledger = Ledger(db_path,spec)
    require(ledger.commit(1,full) and not ledger.commit(1,full),"initial replay")
    e,m = ledger.read()
    require(e==1,"epoch")
    after = model(m)
    ledger.withdraw()
    ledger.close()
    ledger = Ledger(db_path,spec)
    try:
        ledger.commit(1,full)
    except ValueError as exc:
        require(str(exc)=="withdrawn","unexpected exception")
    else:
        raise ValueError("resurrected")
    e,m = ledger.read()
    ledger.close()
    require(e==2,"reopen")
    return after,model(m)


def peer(rank,spec,shard,library,path,edges,coord):
    # Only this statically assigned shard and its connected channels are passed by spawn.
    fn = kernel(library,"f0")
    require((shard.group % len(spec.sizes)==rank).all(),"ownership")
    coord.send_bytes(b"ready")
    require(coord.recv_bytes()==b"go","barrier")
    tick = now()
    local = sources(shard,lambda d:count(fn,d))
    started = now()
    state = Replica(spec,rank,local)
    sent = []
    for level,conn in enumerate(edges):
        bit = 1 << level
        expected = ((1<<bit)-1) << (((rank ^ bit)//bit)*bit)
        frame = spec.encode(1,state.mask,state.m)
        if not rank & bit:
            conn.send_bytes(frame)
        require(conn.poll(20), "missing peer")
        recv = conn.recv_bytes(24000)
        if rank & bit:
            conn.send_bytes(frame)
        conn.close()
        require(state.receive(expected,recv),"lost update")
        require(not state.receive(expected,recv),"duplicate applied")
        sent.append(len(frame))
    full = state.finish()
    stop = now()
    after,prior = transact(path,spec,full)
    done = now()
    report = dict(rank=rank,rows=len(shard.y),sent=sent,full_bytes=len(full),
                  direct=after,prior=prior,count_ns=started-tick,exchange_ns=stop-started,
                  install_withdraw_solve_ns=done-stop,start_ns=tick,done_ns=done)
    coord.send_bytes(json.dumps(report).encode())
    coord.close()


def launch(data,n,profile,library,scratch,truth):
    t0 = now()
    spec = bind(data,n,profile)
    ctx = mp.get_context("spawn")
    pairs = [[] for _ in range(n)]
    for j in range(n.bit_length()-1):
        for k in range(n):
            target = k ^ (1<<j)
            if k < target:
                a,b = ctx.Pipe()
                pairs[k].append(a)
                pairs[target].append(b)
    jobs,controls = [],[]
    try:
        for rank in range(n):
            assigned = data.subset(data.group % n == rank)
            sender,receiver = ctx.Pipe()
            path = scratch/f"r-{rank}.db"
            job = ctx.Process(target=peer,args=(rank,spec,assigned,library,path,
                                               pairs[rank],receiver))
            job.start()
            jobs.append(job)
            controls.append(sender)
            receiver.close()
            for endpoint in pairs[rank]:
                endpoint.close()
        for c in controls:
            require(c.poll(45) and c.recv_bytes()==b"ready","startup")
        t1 = now()
        for c in controls:
            c.send_bytes(b"go")
        stats = []
        for c in controls:
            require(c.poll(45),"missing result")
            stats.append(json.loads(c.recv_bytes()))
        for p in jobs:
            p.join(15)
            require(p.exitcode==0,"worker exit")
    finally:
        for c in controls:
            c.close()
        for p in jobs:
            if p.is_alive():
                p.terminate()
                p.join()
    t2 = now()
    require(sum(e["rows"] for e in stats)==len(data.y),"missing shard")
    require(all(e["direct"]==truth["direct"] and e["prior"]==truth["prior"] for e in stats),
            "independent reference mismatch")
    tstart,tend = min(e.pop("start_ns") for e in stats),max(e.pop("done_ns") for e in stats)
    full = stats[0]["full_bytes"]
    require(all(e["full_bytes"]==full for e in stats),"different serialization")
    by_level = [sum(s["sent"][j] for s in stats) for j in range(n.bit_length()-1)]
    star = sum(e["sent"][0] + full for e in stats[1:])
    # Include header bytes, exclude framing by the local multiprocessing library.
    dense = 3*(D+data.actions)*D*2+40
    packed = 3*((D*(D+1)//2)+data.actions*D)*2+40
    for e in stats:
        del e["direct"], e["prior"]
    return dict(nodes=n,prepare_and_spawn_ns=t1-t0,wall_compute_ns=tend-tstart,
                barrier_collect_exit_ns=t2-t1-(tend-tstart),per_rank=stats,
                messages=n*len(by_level),wire_by_level=by_level,wire_bytes=sum(by_level),
                star_rank0_estimate=star,dense_bytes=n*len(by_level)*dense,
                triangle_bytes=n*len(by_level)*packed)


def main(root,chain,upstream,boot,checkout):
    file = checkout/"hia_residual_probe.py"
    require(sha256(file.read_bytes()).hexdigest()==PINS[file.name],"probe")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as loader
    _,exe,_ = loader.pinned_source(chain,upstream,boot/"native-compiler")
    source = (HERE/"sparse_counts.hepta").read_bytes()
    info = {"hia_source":digest(source),"zlib":zlib.ZLIB_RUNTIME_VERSION,
            "code":{f:digest((HERE/f).read_bytes()) for f in
                    ("peer_run.py","peer_frames.py","count_gate.py")}}
    with TemporaryDirectory() as tmp:
        library,info["build"] = loader.build_kernel(source,exe,Path(tmp))
        for d in DOMAINS:
            cols,data,_ = development(root,d)
            profile = identity(d,cols)
            lock = locked()[d]
            require(profile==lock["manifest"],"profile")
            all_stats = sources(data,lambda b:moments(b.x,b.y,b.actions))
            truth = dict(prior=model(all_stats[:2]),direct=model(all_stats))
            require(truth["prior"]["weights"]==lock["digest"]["prior"] and
                    truth["direct"]["weights"]==lock["digest"]["direct_1_0"],"prior lock")
            # Check the source decomposition against an unsplit calculation as well.
            require(np.array_equal(all_stats.sum(axis=0),moments(data.x,data.y,data.actions)),
                    "partition")
            rows = []
            for n in (1,2,4,8):
                with TemporaryDirectory() as state:
                    result = launch(data,n,profile,library,Path(state),truth)
                    rows.append(result)
                    print(d,n,result["wire_bytes"],result["star_rank0_estimate"],
                          result["wall_compute_ns"],file=sys.stderr,flush=True)
            info[d] = dict(profile=profile,reference=truth,verified_replicas=sum(r["nodes"]
                             for r in rows),rows=len(data.y),runs=rows)
    print(json.dumps(info,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
