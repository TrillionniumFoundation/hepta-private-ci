"""Real two-process local training. Only aggregate model records enter the pipe."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from time import perf_counter_ns as wall,process_time_ns as cpu

import numpy as np
import torch

from ....data import require
from .. import fit
from ..factors.training import explore,budget,summarize,SYNTHETIC
from ..factors.model import consensus
from ..simulator import Local,inventory,classes
from .explore import (REPEATS,CAPS,LAYOUTS,BENCH,STEPS,setup,evidence,endpoint,pack,unpack)

HERE = Path(__file__).resolve().parent
FRAME = struct.Struct("<I")
SAMPLE = struct.Struct("<BHH")
PARAMETERS = 441
SCALAR = np.dtype("<f8")


def adam(x,labels):
    use = labels>=0
    if not use.any():
        for step in STEPS:
            yield step,b""
        return
    torch.manual_seed(24123100)
    net = torch.nn.Sequential(torch.nn.Linear(8,24,dtype=torch.float64),torch.nn.Tanh(),
                              torch.nn.Linear(24,9,dtype=torch.float64))
    optimizer = torch.optim.Adam(net.parameters(),lr=.02)
    inputs = 2*torch.as_tensor(x[use],dtype=torch.float64)-1
    outputs = torch.as_tensor(fit.BITS[labels[use]],dtype=torch.float64)
    for step in range(1,STEPS[-1]+1):
        optimizer.zero_grad(set_to_none=True)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(net(inputs),outputs)
        loss.backward()
        optimizer.step()
        if step in STEPS:
            values = np.concatenate([w.detach().numpy().ravel() for w in net.parameters()])
            require(values.shape==(PARAMETERS,) and np.isfinite(values).all(),"model")
            yield step,values.astype(SCALAR).tobytes()


def warm():
    # Include cold optimizer startup separately from matched fitting measurements.
    a = np.zeros((2,8),bool)
    list(adam(a,np.array([0,1])))
    pack(evidence(a,np.array([0,1])))


def worker(repo,side,stream):
    torch.set_num_threads(1)
    def send(data):
        header = FRAME.pack(len(data))
        require(stream.write(header+data)==len(header)+len(data),"binary report")
    start = cpu()
    roster,reports = fit.sources(repo)
    panels,_ = inventory(repo,roster)
    lib = classes(repo)
    # The 32 repeated partitions reshuffle ownership. The cache is private to this
    # process, accessed only on its assigned half in each independent experiment.
    users = [Local(lib,c) for c in panels["train"]]
    timing = dict(load_ns=cpu()-start)
    start = cpu()
    x,outcomes = explore(users)
    timing["simulation_ns"] = cpu()-start
    start = cpu()
    warm()
    timing["warmup_ns"] = cpu()-start
    first = {}
    forward_cost = {}
    for repetition in range(REPEATS):
        groups,orders = setup(repetition,reports)
        index = groups[side]
        for name,layout in LAYOUTS.items():
            start = cpu()
            local,history = endpoint(x,outcomes,index,orders,layout[side])
            forward_cost[name] = forward_cost.get(name,0)+cpu()-start
            for k in CAPS:
                labels,ties,changed = history[k]
                live = evidence(local,labels)
                count = int((labels>=0).sum())
                send(pack(live)+SAMPLE.pack(count,ties,changed))
                if repetition==0 and k in (16,24) and name in BENCH:
                    first[name,k] = local,labels
    timing["exploration_ns"] = forward_cost
    bench = {}
    for name in BENCH:
        for k in (16,24):
            local,labels = first[name,k]
            n = int((labels>=0).sum())
            # Repeated runs on the identical fitted set. Each call includes packing.
            samples = []
            for _ in range(31):
                t0,w0 = cpu(),wall()
                mask = pack(evidence(local,labels))
                samples.append((cpu()-t0,wall()-w0))
            per = {"one_pass":np.median(samples,axis=0).astype(int).tolist()}
            t0,w0 = cpu(),wall()
            net = adam(local,labels)
            t,w = 0,0
            for step in STEPS:
                actual,parameters = next(net)
                require(step==actual,"Adam checkpoint")
                t += cpu()-t0
                w += wall()-w0
                per[str(step)] = [t,w]
                send(mask+bytes([n])+parameters)
                t0,w0 = cpu(),wall()
            bench[name+str(k)] = per
    timing["fit_ns"] = bench
    send(json.dumps(timing,sort_keys=True).encode())
    stream.flush()


def receive(repo,side):
    t0 = wall()
    result = subprocess.run([sys.executable,"-B","-m","generation.lexical.repair.context.jobs",
                             "endpoint",str(repo),str(side)],stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE,check=False)
    elapsed = wall()-t0
    require(result.returncode==0 and not result.stderr,"endpoint execution")
    data = result.stdout
    offset = frames = 0
    def message():
        nonlocal offset,frames
        size, = FRAME.unpack_from(data,offset)
        offset += FRAME.size
        payload = data[offset:offset+size]
        require(len(payload)==size,"pipe record")
        frames += 1
        offset += size
        return payload
    model = {}
    for r in range(REPEATS):
        for name in LAYOUTS:
            for k in CAPS:
                payload = message()
                live = unpack(payload[:21])
                n,ties,changed = SAMPLE.unpack(payload[21:])
                require(n<=41 and max(ties,changed)<=(k-10)*41,"aggregate bounds")
                model[r,name,k] = live,n,ties,changed
    brains = {}
    for name in BENCH:
        for k in (16,24):
            for step in STEPS:
                payload = message()
                n = payload[21]
                live,m,_,_ = model[0,name,k]
                require(n==m and np.array_equal(live,unpack(payload[:21])),"matched training")
                params = np.frombuffer(payload[22:],SCALAR)
                require(len(params)==(PARAMETERS if n else 0),"network payload")
                brains[name,k,step] = params
    digest = hashlib.sha256(data[:offset]).hexdigest()
    model_bytes = offset
    profile = message()
    require(offset==len(data),"unexpected trailing data")
    timeline = json.loads(profile)
    timeline.update(wall_ns=elapsed,received=len(data),frames=frames,profile_bytes=len(profile))
    return model,brains,digest,model_bytes,timeline


def prepare(repo):
    start = wall()
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(receive,repo,side) for side in (0,1)]
        left,right = [j.result() for j in jobs]
    interval = wall()-start
    a,b = left[0],right[0]
    joined = {}
    stats = {}
    for name in LAYOUTS:
        for cap in CAPS:
            rows = []
            for i in range(REPEATS):
                key = i,name,cap
                (x,n,t1,c1),(y,m,t2,c2) = a[key],b[key]
                live = x & y
                joint = live.sum(axis=1)
                # The union of contradictions gives the same mask as the intersection.
                require(np.array_equal(live,~((~x)|(~y))),"merged bits")
                joined[key] = x,y,live
                rows.append(dict(success=n+m,identified=int((joint==1).all()),
                                 unique=int((joint==1).sum()),empty=int((joint==0).sum()),
                                 certified=int((consensus(SYNTHETIC,~live)>=0).sum()),
                                 ties=t1+t2,priority_changes=c1+c2))
            stats[name+str(cap)] = {k:summarize([r[k] for r in rows]) for k in rows[0]}
    nets = {}
    counts = {}
    for index,p in left[1].items():
        name,cap,step = index
        n,m = a[0,name,cap][1],b[0,name,cap][1]
        q = right[1][index]
        nets[index] = ((p*n+q*m)/(n+m) if n and m else p if n else q if m else None)
        counts[name+str(cap)] = [n,m]
    manifest = dict(training=stats,digests=[left[2],right[2]],first_fit_sizes=counts,
                    actual_per_process=budget(82,46),
                    budgets={str(k):budget(82,k) for k in CAPS},
                    data_bytes_before_timing=[left[3],right[3]])
    times = dict(elapsed_ns=interval,workers=[left[4],right[4]])
    return manifest,times,(joined,nets)


if __name__=="__main__":
    if sys.argv[1]=="endpoint":
        require(len(sys.argv)==4 and sys.argv[3] in ("0","1") and not sys.stdout.isatty(),
                "internal endpoint")
        worker(Path(sys.argv[2]),int(sys.argv[3]),sys.stdout.buffer)
    else:
        report,times,_ = prepare(Path(sys.argv[1]))
        print(json.dumps(times,sort_keys=True,indent=2),file=sys.stderr)
        fit.emit(report)
