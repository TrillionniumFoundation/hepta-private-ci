"""Differential tests against the immutable memory experiment and synthetic long histories."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"

from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
from time import perf_counter_ns
import tracemalloc

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.with_name("causal_mem_20261229")
PIN = "0560a9a7464527aa9d88c96e204429a0c9e9c5392476a7001bcbac59999daa12"
RAW = (BASE/"RESULT.json").read_bytes()
if sha256(RAW).hexdigest() != PIN:
    raise ValueError("prior result changed")
RECORDED = json.loads(RAW)
for name, digest in RECORDED["files"].items():
    if sha256((BASE/name).read_bytes()).hexdigest() != digest:
        raise ValueError("prior source changed")

from journal import Journal, ROW
from forest import Node
from memory import Owner, SLOTS, FORMAT, wire
from probe import CUT, check_prediction, golden, negative, reject
from slot import Kernel, require, sha


def opened_elsewhere(path):
    child = subprocess.run([sys.executable,"-B","-c",
        "import sys,fcntl\n"
        "f=open(sys.argv[1],'a+b')\n"
        "try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)\n"
        "except BlockingIOError: sys.exit(37)",str(path)],timeout=20)
    require(child.returncode == 37,"independent lock contention")


def visible(catalog, old, blocked):
    # Filter a full-list snapshot solely by the latest tombstones.
    ids = {s:[i for i in old["ids"][s] if catalog["frames"][i-1]["source"] not in blocked]
           for s in SLOTS}
    values = {s:None if not ids[s] else [catalog["frames"][i-1][s]
              for i in (ids[s][0],ids[s][-1])] for s in SLOTS}
    return dict(old,blocked=blocked,ids=ids,values=values)


def versions(owner, rows, n, catalog):
    require(owner.state == rows[n-1][1],"full current state")
    checked = denied = 0
    current = rows[n-1][1]
    for idx, (_,older,_,_) in enumerate(rows[:n],1):
        if older["epoch"] != current["epoch"]:
            reject(lambda:owner.read(idx),"read barrier")
            denied += 1
        else:
            expected = visible(catalog,older,current["blocked"])
            require(owner.read(idx,history=True) == expected,"logical history")
            require(owner.read(idx)["values"] == expected["values"],"historical endpoints")
            checked += 1
    return checked,denied


def child(directory, preset, phase, tip):
    trace = RECORDED["runs"][preset]
    catalog,root = trace["catalog"],trace["catalog_sha256"]
    path = directory/"journal"
    rows = golden(catalog)
    start,end = {"prefix":(0,CUT),"resume":(CUT,len(rows)),
                 "cold":(len(rows),len(rows))}[phase]
    build = directory/phase
    build.mkdir()
    k = None if phase=="cold" else Kernel(build)
    begin = perf_counter_ns()
    with Journal(path,catalog,root,tip,k) as owner:
        elapsed = perf_counter_ns()-begin
        require(len(owner.versions)==start+1 and (not k or k.calls==0),"cold replay")
        opened_elsewhere(path)
        reject(lambda:Journal(path,catalog,root,tip),None,BlockingIOError)
        checks = denied = previous = retries = 0
        failures = []
        calls = []
        if start:
            checks,denied = versions(owner,rows,start,catalog)
            check_prediction(owner,start)
        for i in range(start,end):
            before = k.calls
            negative(owner,rows,i,failures)
            if i in (CUT,11,14):
                original = dict(rows[1][0],parent=owner.versions[1].tip)
                require(owner.apply(original)==dict(duplicate=True,receipt=owner.versions[2].tip),
                        "duplicate changed")
                retries += 1
            q = dict(rows[i][0],parent=owner.tip)
            require(owner.apply(q) == dict(duplicate=False,receipt=owner.tip),"receipt")
            require(path.stat().st_size==(i+1)*ROW.size, "growth")
            a,b = versions(owner,rows,i+1,catalog)
            checks += a
            denied += b
            previous += int(check_prediction(owner,i+1) is not None)
            calls.append(k.calls-before)
        if not k:
            reject(lambda:owner.apply(owner.request("new","HOLD","MEM")),"read-only")
        metrics = dict(phase=phase, cold_replayed=start, replay_ns=elapsed, appended=end-start,
                       hia_calls=calls, denied=failures, idempotent_retries=retries,
                       checked_read_versions=checks,denied_cross_epoch=denied,
                       next_predictions=previous,lock_contention_denied=True,tip=owner.tip)
        (directory/f"{phase}.json").write_bytes(wire(metrics))
        if phase=="prefix":
            os._exit(73)


def faults(directory,preset,tip):
    t=RECORDED["runs"][preset]
    catalog,root = t["catalog"],t["catalog_sha256"]
    rows = (directory/"journal").read_bytes()
    size = ROW.size
    checked = []
    path = directory/"corrupt"
    for name,data in [
        ("missing interior",rows[:3*size]+rows[4*size:]),
        ("lost suffix",rows[:-size]),
        ("partial record",rows[:-1]),
        ("trailing byte",rows+b"0"),
        ("duplicate",rows[:size]+rows),
        ("reordered",rows[size:2*size]+rows[:size]+rows[2*size:]),
    ]:
        path.write_bytes(data)
        reject(lambda:Journal(path,catalog,root,tip),None)
        checked.append(name)
    for name,offset in (("magic",0),("root",8),("parent",40),("id",72),("sequence",104),
                        ("generation",112),("action",120),("argument",128),("epoch",136),
                        ("watermark",152),("tail",168),("first",184),("latest",200),
                        ("value",216),("padding",248)):
        raw = bytearray(rows)
        raw[8*size+offset] ^= 1
        path.write_bytes(raw)
        reject(lambda:Journal(path,catalog,root,tip),None)
        checked.append(name)
    path.write_bytes(rows)
    reject(lambda:Journal(path,dict(catalog,preset="different"),root,tip),"catalog pin")
    reject(lambda:Journal(path,catalog,root,root),"external tip mismatch")
    return checked+["changed catalog","wrong witness"]


def replay(directory,preset):
    directory.mkdir()
    t = RECORDED["runs"][preset]
    tip = t["catalog_sha256"]
    phases = []
    for phase in ("prefix","resume","cold"):
        proc = subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"--child",
                               str(directory),preset,phase,tip],timeout=40)
        require(proc.returncode == (73 if phase=="prefix" else 0),"process exit")
        m = json.loads((directory/f"{phase}.json").read_bytes())
        require(m["phase"] == phase,"instrumentation")
        tip = m["tip"]
        phases.append(dict(m,exit_code=proc.returncode))
    require(sum(len(p["denied"]) for p in phases)==27,"negative control count")
    require(sum(p["next_predictions"] for p in phases)==8,"prediction count")
    stat = (directory/"journal").stat()
    return dict(catalog_sha256=t["catalog_sha256"],prior_bytes=t["journal_bytes"],
                bytes=stat.st_size,allocated=512*stat.st_blocks,phases=phases,
                damage_rejections=faults(directory,preset,tip))


def synthetic(n):
    return dict(schema=FORMAT,authority="DENY_ALL",preset="synthetic",
                frames=[dict(index=i,source="mass" if i<=n//2 else f"s{i}",
                             generation=1 if i<=n else 2,
                             MEM=[i,-i,0,i],PRED=[i,1,-i,0]) for i in range(1,n+2)])


def differential(directory,kernel,n=512):
    """Hot branching, arbitrary re-reads, old real snapshot writer as oracle."""
    catalog = synthetic(n*2)
    r = random.Random(7124)
    root = sha(wire(catalog))
    old = directory/"old"
    old.mkdir()
    new = directory/"diff"
    next_frame = 1
    rollbacks = reads = revocations = 0
    with Journal(new,catalog,root,root,kernel) as current, Owner(old,catalog,root,root,kernel) as prior:
        pending = None
        for i in range(n):
            if pending:
                op,arg = "WRITE",dict(slot="PRED",index=pending)
                pending = None
            elif i >= 6 and r.random()<.30:
                op,arg = "ROLLBACK",r.randrange(1,i)
                rollbacks += 1
            elif i>60 and "mass" not in current.blocked:
                op,arg = "REVOKE","mass"
                next_frame = n+1
            elif i>60 and prior.state["ids"]["MEM"] and r.random()<.20:
                event = r.choice(prior.state["ids"]["MEM"])
                op,arg = "REVOKE",catalog["frames"][event-1]["source"]
                revocations += 1
            else:
                while catalog["frames"][next_frame-1]["source"] in current.blocked:
                    next_frame += 1
                pending = next_frame
                op,arg = "WRITE",dict(slot="MEM",index=next_frame)
                next_frame += 1
            for owner in (current,prior):
                owner.apply(owner.request(f"op-{i}",op,arg))
            require(current.state==prior.state,"differential")
            for _ in range(3):
                index = r.randrange(1,i+2)
                require(current.read(index,history=True)==
                        visible(catalog,prior.states[index],prior.state["blocked"]),"old branch")
                reads += 1
        tip = current.tip
    with Journal(new,catalog,root,tip) as restored:
        require(restored.state==prior.state,"cold differential")
        for index in range(1,n+1):
            require(restored.read(index,history=True)==
                    visible(catalog,prior.states[index],prior.state["blocked"]),"cold branches")
    return dict(commits=n,rollbacks=rollbacks,revocations=revocations+1,
                hot_branch_reads=reads,cold_branch_reads=n,
                measured_prior=sum(p.stat().st_size for p in old.glob("*.json")),
                measured_new=new.stat().st_size,tip=tip)


if __name__=="__main__" and len(sys.argv)>1 and sys.argv[1]=="--child":
    child(Path(sys.argv[2]),*sys.argv[3:])
    sys.exit()


def forest_check(n=10000):
    r = random.Random(42)
    nodes = [None]
    for i in range(1,n+1):
        nodes.append(Node(r.choice(nodes),i))
        for _ in range(3):
            node = nodes[r.randrange(1,i+1)]
            if r.random()<.35:
                node.erase()
            values = node.visible()
            require(node.bounds() == ((values[0],values[-1]) if values else (0,0)), "forest")
    return dict(nodes=n,checked=3*n,seed=42)


def long_history(directory,kernel,n=8192):
    path = directory/"long"
    reference = directory/"old-prefix"
    reference.mkdir()
    catalog = synthetic(n)
    root = sha(wire(catalog))
    start_calls = kernel.calls
    growth = set()
    timings = []
    totals = []
    old_size = old_max = text_ids = prefix_bytes = 0
    with Journal(path,catalog,root,root,kernel) as owner, Owner(reference,catalog,root,root,kernel) as old:
        def run(op,arg):
            seq = len(owner.versions)
            q = owner.request(f"r{seq}",op,arg)
            before = kernel.calls
            start = perf_counter_ns()
            owner.apply(q)
            dt = perf_counter_ns()-start
            growth.add(path.stat().st_size-(seq-1)*ROW.size)
            timings.append((dt,kernel.calls-before))
            return q
        for i in range(1,n+1):
            for s in SLOTS:
                arg = dict(slot=s,index=i)
                q = run("WRITE",arg)
                # Old complete snapshots differ only in their two ID lists.
                # The old parent hashes have exactly the same JSON width.
                text_ids += len(str(i)) + int(i!=1)
                base = dict(owner.read(),ids={s:[] for s in SLOTS},blocked=[])
                estimate = len(wire(dict(request=q,state=base))) + text_ids
                old_size += estimate
                old_max = max(old_max,estimate)
                if q["seq"] <= 256:
                    old.apply(old.request(q["op_id"],"WRITE",arg))
                    size = (reference/f"{q['seq']:020}.json").stat().st_size
                    require(size == estimate, "baseline byte accounting")
                    prefix_bytes += size
            if i in (128,512,2048,n):
                stat = path.stat()
                totals.append(dict(writes=2*i,last_prior_record_bytes=estimate,
                    calculated_prior_bytes=old_size,measured_bytes=stat.st_size,
                    allocated_bytes=stat.st_blocks*512))
        initial_count = len(timings)
        initial_cost = sum(t for t,_ in timings)
        initial_max = max(t for t,_ in timings)
        run("REVOKE","mass")
        first_revoke = dict(removed_write_nodes=n,ns=timings[-1][0],hia_calls=timings[-1][1])
        require(owner.state["ids"]["MEM"]==list(range(n//2+1,n+1)),"bulk remove")
        run("ROLLBACK",2*n)
        require(owner.state["ids"]["PRED"]==list(range(n//2+1,n+1)),"no resurrection")
        for i in range(n//2+1,n-7):
            run("REVOKE",f"s{i}")
            require(owner.current.first==(i+1,i+1) and owner.current.last==(n,n),"advance oldest")
        run("ROLLBACK",n)
        require(owner.current.last==(0,0),"early history empty")
        run("ROLLBACK",2*n)
        require(owner.state["ids"]=={s:list(range(n-7,n+1)) for s in SLOTS},"restore suffix")
        require(owner.previous_prediction()["previous"]==n,"usable prediction")
        run("UPGRADE",None)
        require(owner.previous_prediction() is None,"wrong model version")
        for s in SLOTS:
            run("WRITE",dict(slot=s,index=n+1))
        require(owner.previous_prediction()["previous"]==n+1,"new model version")
        tip = owner.tip
        final = owner.state
        count = len(owner.versions)-1
        require(count*ROW.size==path.stat().st_size and growth=={ROW.size},"record bound")
        actual_calls = sum(c for _,c in timings)
        require(max(c for _,c in timings)<=6 and actual_calls==kernel.calls-start_calls-256,
                "HIA bound")
    start = perf_counter_ns()
    with Journal(path,catalog,root,tip) as cold:
        replay_ns = perf_counter_ns()-start
        require(cold.state==final,"cold replay mismatch")
        require(cold.read(2*n,history=True)["ids"]=={s:list(range(n-7,n+1)) for s in SLOTS},
                "cold redaction")
        pre = perf_counter_ns()
        for _ in range(1000):
            cold.read(2*n)
        query_ns = perf_counter_ns()-pre
    # Separate pass to avoid profiler overhead on reported replay time.
    tracemalloc.start()
    with Journal(path,catalog,root,tip) as measured:
        live,peak = tracemalloc.get_traced_memory()
        require(measured.tip == tip, "profile replay")
    tracemalloc.stop()
    return dict(catalog_bytes=len(wire(catalog)),catalog_sha256=root,writes=initial_count,
                write_total_ns=initial_cost,write_slowest_ns=initial_max,
                prior_same_layout_prefix_commits=256,prior_measured_prefix_bytes=prefix_bytes,
                prior_max_record_bytes=old_max,write_prefixes=totals,bulk_revoke=first_revoke,
                post_write_operations=count-initial_count,
                simple_source_revocations=n//2-8,commits=count,record_sizes=sorted(growth),
                logical_bytes=path.stat().st_size,allocated_bytes=path.stat().st_blocks*512,
                slowest_commit_ns=max(t for t,_ in timings),slot_calls=actual_calls,
                slot_calls_per_commit_max=max(c for _,c in timings),replay_ns=replay_ns,
                cold_python_live_bytes=live,cold_python_peak_bytes=peak,
                historical_endpoint_1000_reads_ns=query_ns,tip=tip)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        directory=Path(tmp)
        kernel=Kernel(directory)
        result=dict(schema="HCIXV001",authority="DENY_ALL",host_effects=0,record_bytes=ROW.size,
                   replay_source=PIN,python=sys.version.split()[0],openblas_threads=1,
                   files={n:sha((HERE/n).read_bytes()) for n in ("journal.py","forest.py","verify.py")},
                   recordings={preset:replay(directory/preset,preset)
                               for preset in ("compact","0.1B","0.5B","1B")},
                   forest=forest_check(),differential=differential(directory,kernel),
                   long=long_history(directory,kernel),kernel=kernel.info)
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
