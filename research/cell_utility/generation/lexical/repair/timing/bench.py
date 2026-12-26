"""Time whole training requests, then execute all accepted proposals from fresh states."""
from contextlib import contextmanager
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter_ns as wall

import numpy as np

from ....data import require
from .. import fit
from ..context.adapt import Scenario,execute,frame,extended,panels,MORE
from ..context.score import first_candidate,network
from .methods import METHODS,LAYOUTS,schedule,size,combine
from .worker import TIMING,READY


def read(endpoint,n):
    data = endpoint.stdout.read(n)
    require(len(data)==n,"worker message missing")
    return data


@contextmanager
def endpoints(repo):
    workers = []
    start = wall()
    try:
        for side in (0,1):
            workers.append(subprocess.Popen(
                [sys.executable,"-B","-m","generation.lexical.repair.timing.worker",str(repo),str(side)],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE))
        ready = [READY.unpack(read(w,READY.size)) for w in workers]
        cold = dict(wall_ns=wall()-start,load_cpu_ns=[r[0] for r in ready],
                    warm_cpu_ns=[r[1] for r in ready],ready_bytes=2*READY.size)
        yield workers,cold
    finally:
        for w in workers:
            w.stdin.close()
        for w in workers:
            require(w.wait()==0 and not w.stderr.read(),"endpoint completion")
            w.stdout.close()
            w.stderr.close()


def dispatch(workers,layout,method,first):
    command = bytes([LAYOUTS.index(layout)*4+METHODS.index(method)])
    start = wall()
    for i in (first,1-first):
        workers[i].stdin.write(command)
        workers[i].stdin.flush()
    raw = [read(w,size(method)) for w in workers]
    merged = combine(method,raw)
    elapsed = wall()-start
    times = [TIMING.unpack(read(w,TIMING.size)) for w in workers]
    cost = dict(train_wall_ns=elapsed,local_cpu_ns=sum(t[0] for t in times),
                max_local_wall_ns=max(t[1] for t in times),fit_cpu_ns=sum(t[2] for t in times),
                max_fit_wall_ns=max(t[3] for t in times),setup_explore_cpu_ns=sum(t[4] for t in times),
                commands=2,models=sum(len(v) for v in raw),profile=2*TIMING.size)
    return merged,cost,tuple(packet[:21] for packet in raw)


def reference(repo):
    keys,_ = fit.sources(repo)
    tasks = panels(repo,keys)[0]["mms"]
    lib = extended(repo)
    targets = []
    for record in tasks:
        u = Scenario(lib,record)
        view = u.copy().ask()
        ok,_,state = execute(u,view,fit.hand(view.bits),True)
        require(ok,"hand reference")
        targets.append(state)
    require(len(targets)==160,"panel size")
    return lib,tasks,targets


def deploy(bundle,model):
    lib,tasks,targets = bundle
    users = [Scenario(lib,r) for r in tasks]
    original = [frame(user) for user in users]
    views = [user.ask() for user in users]
    data = np.array([v.bits for v in views],bool)
    allowed = first_candidate(fit.dictionary(data),model[0])
    if model[1] is not None:
        forecasts = network(data,model[1],9)
        allowed = np.where(allowed==forecasts,forecasts,-1)
    count = changed = failed = written = accepted = 0
    for user,view,a,baseline,expected in zip(users,views,allowed,original,targets):
        require(frame(user)==baseline and not view.speed,"target domain")
        if a<0:
            continue
        accepted += 1
        for action in fit.SUBSETS[a]:
            user.request(action)
            written += 1
            require(frame(user)==baseline,"unexpected mutation")
        if view.abroad and not view.preference:
            user._call(MORE[0])
            written += 1
            require(frame(user)==baseline,"unexpected context mutation")
        answer = user.available()
        verified = user.terminal()
        require(frame(user)==baseline and answer==verified,"terminal audit")
        match = user.world.user_tools.db==expected
        failed += int(not verified)
        changed += int(not match)
        count += int(match and verified)
    reads = sum(v.count for v in views)
    return dict(passed=count,changed=changed,failed=failed,refused=len(users)-accepted,
                reads=reads,writes=written,checks=accepted,calls=reads+written+accepted),allowed


def summary(data):
    return dict(median=median(data),low=min(data),high=max(data))


def describe(rows):
    result = {}
    for method in METHODS:
        chosen = [r[method] for r in rows]
        first = chosen[0]
        require(all(c["quality"]==first["quality"] for c in chosen),"replay stability")
        byte_keys = ("commands","models","profile")
        result[method] = dict(quality=first["quality"],
            timings={k:summary([c[k] for c in chosen]) for k in first if k.endswith("_ns")},
            bytes={k:first[k] for k in byte_keys})
    differences = {}
    for control in ("D","P","M"):
        differences[control] = {}
        for key in ("train_wall_ns","fit_cpu_ns","total_wall_ns"):
            delta = [block[control][key]-block["E"][key] for block in rows]
            ratios = [block[control][key]/block["E"][key] for block in rows]
            differences[control][key] = dict(extra=summary(delta),ratio=summary(ratios),
                                              e_faster=sum(v>0 for v in delta),
                                              tied=delta.count(0),e_slower=sum(v<0 for v in delta))
    return dict(methods=result,paired=differences,blocks=rows)


def study(repo):
    started = wall()
    benchmark = reference(repo)
    reference_ns = wall()-started
    runs = {k:[] for k in LAYOUTS}
    witness = {}
    with endpoints(repo) as (workers,cold):
        for block in range(8):
            for layout in (LAYOUTS if block%2==0 else LAYOUTS[::-1]):
                one = {}
                for position,method in enumerate(schedule(block)):
                    order = (position+block//4)%2
                    model,bill,cert = dispatch(workers,layout,method,order)
                    start = wall()
                    quality,allowed = deploy(benchmark,model)
                    bill["use_wall_ns"] = wall()-start
                    bill["total_wall_ns"] = bill["train_wall_ns"]+bill["use_wall_ns"]
                    bill.update(position=position,first=order,quality=quality)
                    one[method] = bill
                    if layout in witness:
                        prior,prediction = witness[layout]
                        require(prior==cert,"identical live candidate sets")
                        if method!="M" and prediction is not None:
                            require(np.array_equal(allowed,prediction),"identical approved masks")
                    if layout not in witness or method!="M":
                        witness[layout] = cert,(None if method=="M" else allowed)
                require(one["D"]["quality"]==one["E"]["quality"]==one["P"]["quality"],
                        "different equivalent readout")
                runs[layout].append(one)
    whole = wall()-started
    return dict(reference_wall_ns=reference_ns,cold=cold,total_benchmark_ns=whole,
                train_per_run=dict(tasks=82,reads=410,writes=3034,checks=1968,calls=5412),
                layouts={k:describe(rows) for k,rows in runs.items()})


if __name__=="__main__":
    fit.emit(study(Path(sys.argv[1])))
