"""Cold and repeated coordinator-side measurements."""
from collections import Counter
from statistics import median
from time import process_time_ns,perf_counter_ns
from pathlib import Path
import sys,json,subprocess
from prefix import read,task_root,split,encoded
from ..direct_repeated.study import check,TEACHERS
from ..direct_compose_state.simulator import env
from ..direct_compose_state.replay import collect
from ..direct_compose_rank.candidate import visible,frame
from ..direct_compose_schema.codec import Codec,schema
from ..direct_compose_exit.force import Controller
from ..direct_compose_needed.request import dispatch
from ..direct_compose_needed.replay import ordering,provider
from .wire import connection,Stream,pack,unpack,difference,MODES,BEGIN,END,GET,ACK,FIN,DECISION
from .worker import reply


def prepare(archive,d):
    arrays = []
    keys = None
    for name in TEACHERS:
        tasks,episodes = read(archive,d,name)
        _,held = split(tasks)
        check(keys is None or keys==held,"group roster")
        keys = held
        fixtures = {}
        for e in episodes:
            k = task_root(d,e["task_id"])
            if k in held:
                path = collect(d,None,dict(messages=visible(e["messages"])))
                check(not path.problems,"trace")
                fixtures[k,e["trial"]] = ([(a.name,a.arguments) for a in path.writes],any(path.responses))
        arrays.append([fixtures[k,i] for k in held for i in range(4)])
    return arrays


def reference(engine,arrays,old,order):
    audit = []
    ctrl = Controller(old)
    for group in zip(*arrays,strict=True):
        states = tuple(reply(engine,v) for v in group)
        active,i,_ = dispatch(ctrl,"state_normal","attached",order,provider(states))
        audit.append((active,i,states))
    return audit


def group_call(index,ctrl,order,streams,codec,mode):
    sizes = {}
    received = {}
    def invoke(i,step):
        peer = streams[i]
        if step=="attached":
            check(i not in received and 0<=index<DECISION,"activation")
            peer.message(index)
            meta = peer.receive(3)
            if meta[1]:
                length = peer.receive(4)
                sizes[i], = unpack(">I",length)
                meta += length
            received[i] = [meta,None]
            return meta
        check(step=="raw" and i in sizes,"query")
        peer.message(GET)
        state = codec.decode(peer.read_frame(mode,sizes[i]),mode,sizes[i])
        received[i][1] = state
        peer.message(ACK)
        return state
    active,winner,bill = dispatch(ctrl,"state_normal","attached",order,invoke)
    for i in active:
        streams[i].message(DECISION+winner)
    return active,winner,received,bill


def batch(streams,ctrl,order,codec,mode,audit,expected):
    started = perf_counter_ns()
    for s in streams:
        s.send(bytes([BEGIN,MODES.index(mode)]))
    check(all(s.code()==ACK for s in streams),"ready")
    before = [s.counts() for s in streams]
    clocks = []
    records = []
    t0,c0 = perf_counter_ns(),process_time_ns()
    for k in range(len(audit)):
        begin = perf_counter_ns()
        records.append(group_call(k,ctrl,order,streams,codec,mode))
        clocks.append(perf_counter_ns()-begin)
    cpu = process_time_ns()-c0
    wall = perf_counter_ns()-t0
    pairs = [difference(a,s.counts()) for a,s in zip(before,streams,strict=True)]
    for s in streams:
        s.message(END)
    check(all(s.code()==END for s in streams),"complete")
    enclosed = perf_counter_ns()-started
    ledger = Counter()
    for (activated,i,received,bill),(active,winner,states) in zip(records,audit,strict=True):
        check(active==activated and i==winner,"selection")
        for peer,(meta,body) in received.items():
            c = states[peer]
            check(meta==frame(c,"local")+(pack(">I",len(c.delta)) if c.rows else b""),"meta")
            if body is not None:
                check(body==c.delta,"exact reconstruction")
        ledger.update(bill)
    count = sum(map(sum,pairs))
    check(count==expected,"bytes")
    ordered = sorted(clocks)
    return dict(mode=mode,pairs=pairs,application=count,barrier=15,groups=len(audit),calls=ledger["dispatch"],
                writes=ledger["writes"],frames=ledger["state_queries"],cpu_ns=cpu,wall_ns=wall,
                enclosed_ns=enclosed,median_ns=median(clocks),p95_ns=ordered[(95*len(clocks)-1)//100],
                peak_ns=max(clocks),groups_per_sec=10**9*len(audit)//wall,bytes_per_sec=10**9*count//wall)


def benchmark(archive,d,transport,prepared,arrays,codec,old,order,audit,comparison):
    peers,workers = [],[]
    start = perf_counter_ns()
    setup = 0
    stamps = []
    try:
        for slot,items in enumerate(arrays):
            mark = perf_counter_ns()
            local,remote = connection(transport)
            setup += perf_counter_ns()-mark
            peer = Stream(local)
            peers.append(peer)
            with remote:
                argv = [sys.executable,"-B","-m",__package__+".worker",str(remote.fileno()),
                        str(Path(archive).resolve()),d,str(slot),prepared]
                p = subprocess.Popen(argv,pass_fds=(remote.fileno(),),stdin=subprocess.PIPE,stdout=subprocess.PIPE)
                workers.append(p)
            body = encoded(items)
            p.stdin.write(body)
            p.stdin.close()
            stamps.append(len(body))
            peer.send(bytes([1,slot,int(d=="retail"),int(prepared=="cache")]))
        check(all(s.code()==ACK for s in peers),"bootstrap")
        ready = perf_counter_ns()-start
        ctrl = Controller(old)
        runs = []
        for rep in range(-1,5):
            n = (rep+1)%len(MODES)
            for mode in MODES[n:]+MODES[:n]:
                expected = comparison["fixed"]+comparison["modes"][mode]["frames"]["payload"]
                row = batch(peers,ctrl,order,codec,mode,audit,expected)
                row["rep"] = rep
                runs.append(row)
        stop = perf_counter_ns()
        for s in peers:
            s.message(FIN)
        check(all(s.code()==FIN for s in peers),"termination")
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
            check([job["counts"][::-1] for job in jobs]==row["pairs"],"directional bytes")
            for name,field in (("calls","calls"),("packets","frames"),("writes","writes")):
                check(sum(job[name] for job in jobs)==row[field],"work")
            row["workers_ns"] = [job["cpu_ns"] for job in jobs]
            row["service_ns"] = sum(job["service_ns"] for job in jobs)
            row["encode_ns"] = sum(job["encode_ns"] for job in jobs)
        return dict(startup_ns=ready,socket_ns=setup,shutdown_ns=shutdown,bootstrap=stamps,
                    telemetry=[r["telemetry"] for r in reports],opening=[r["opening"] for r in reports],
                    setup_bytes=15,shutdown_bytes=6,connections=[s.counts() for s in peers],runs=runs)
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
    codec = Codec(schema(engine.base))
    order = ordering(plans["rules"]["state_normal"]["optimum"],old["order"],"fixed")
    audit = reference(engine,arrays,old,order)
    ref = perf_counter_ns()-t
    data = {}
    for transport,mode in (("tcp","on_demand"),("unix","cache"),("tcp","cache"),("unix","on_demand")):
        data[transport+"/"+mode] = benchmark(archive,d,transport,mode,arrays,codec,old,order,audit,comparison)
    return dict(prep_ns=prep,audit_ns=ref,variants=data)
