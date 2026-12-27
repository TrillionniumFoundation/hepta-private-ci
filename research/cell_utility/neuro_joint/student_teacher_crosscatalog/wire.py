"""Local pipes exercise lookup and installation. Deterministic vectors are not trial outcomes."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
import os
from pathlib import Path
from resource import getrusage,RUSAGE_CHILDREN
import subprocess
import sys
from time import perf_counter_ns,process_time_ns

from . import device as d

packet = d.packet
HOME = Path(__file__).parent
MODULE = "neuro_joint.student_teacher_crosscatalog.wire"
ATTEMPTS = 512
ROUTES = tuple(combinations(range(4),2))


def get(fd,size):
    parts = bytearray()
    while len(parts)<size:
        raw = os.read(fd,size-len(parts))
        if not raw:
            raise EOFError("premature stop")
        parts.extend(raw)
    return bytes(parts)


def send(fd,raw):
    sent = 0
    while sent<len(raw):
        n = os.write(fd,raw[sent:])
        d.require(n>0)
        sent += n


def vector(j,m):
    # A public deterministic enumeration slice. The assignment ++-- is
    # shared only inside this synthetic provider and in after-the-fact checks.
    if m is None:
        return (0,1,2,3)
    x = (j*104729+j*j*37+113)//7
    return tuple((x>>(2*p))%4 for p in range(m))


def response(j,slot,cue):
    a = (j*11+5*slot+j//8+j//31)%8
    relative = (0,0,1,1,1,-1,packet.PROOF,packet.PROOF)[a]
    return packet.message(cue,relative if cue<2 else -relative)


def directory(m):
    seen = 0
    stream = sha256()
    j = 0
    while (order:=os.read(0,1)):
        tokens = vector(j,m)
        slot,count = d.choose(order,tokens)
        seen += count
        reply = response(j,slot,tokens[slot])
        send(1,reply)
        stream.update(order+reply)
        j += 1
    return dict(requests=j,visits=seen,commands=stream.hexdigest())


def examples(round_id,node):
    # Current data is also public synthetic test-vector input and never
    # travels as part of the historical downlink.
    for j in range(4):
        cue = (round_id+node+j)%4
        yield cue,packet.message(cue,(-1,0,1,1)[(node+round_id//4+j)%4])


def receiver(node):
    consumed = sha256()
    outputs = sha256()
    for session in range(ATTEMPTS):
        body = get(0,2)
        consumed.update(body)
        current = d.current_prior(body)
        for cue,visible in examples(session,node):
            current = d.update(current,visible)
            outputs.update(bytes([d.decide(current,(cue+1)%4)]))
    d.require(os.read(0,1)==b"")
    return dict(accepted=ATTEMPTS,stream=consumed.hexdigest(),answers=outputs.hexdigest())


def oracle(node,blocks):
    # Direct per-hypothesis likelihood, independent of the online decoder.
    signatures = sha256()
    for session,old in enumerate(blocks):
        weights = []
        for subset in ROUTES:
            candidate = 1
            for i,v in enumerate(old):
                sign = v if i in subset else -v
                if sign==-13:
                    candidate = 0
                elif 0<sign<13:
                    candidate *= 3**sign
            weights.append(candidate)
        now = [w+z for w,z in zip(weights,weights[::-1],strict=True)]
        for i,data in examples(session,node):
            index,symbol = packet.receive(data)
            for j,subset in enumerate(ROUTES):
                if (symbol>0 and index in subset) or (symbol<0 and index not in subset):
                    now[j] *= 3
            target = (i+1)%4
            pos = sum(w for subset,w in zip(ROUTES,now,strict=True) if target in subset)
            neg = sum(now)-pos
            code = sum(int(pos*3**max(-h,0)>neg*3**max(h,0))+
                       int(pos*3**max(-h,0)>=neg*3**max(h,0)) for h in range(-9,10))
            signatures.update(bytes([code]))
    return signatures.hexdigest()


def child(role,index):
    cpu,wall = process_time_ns(),perf_counter_ns()
    if role=="source":
        raw = bytes.fromhex(json.loads((HOME/"model.json").read_text())["model"])
        send(1,raw)
        metadata = dict(loaded=len(raw))
    elif role=="directory":
        metadata = directory(index or None)
    else:
        d.require(role=="receiver" and index in (0,1,2))
        metadata = receiver(index)
    metadata["work"] = [process_time_ns()-cpu,perf_counter_ns()-wall]
    print(json.dumps(metadata,sort_keys=True),file=sys.stderr)


def launch(role,index):
    return subprocess.Popen([sys.executable,"-B","-m",MODULE,role,str(index)],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)


def finish(worker):
    worker.stdin.close()
    d.require(not worker.stdout.read())
    message = worker.stderr.read()
    status = worker.wait(timeout=20)
    if status:
        raise RuntimeError(message.decode())
    return json.loads(message),len(message)


def consume():
    artifact = json.loads((HOME/"model.json").read_text())
    pin = artifact["sha256"]
    start = process_time_ns(),perf_counter_ns()
    provider = launch("source",0)
    try:
        raw = get(provider.stdout.fileno(),d.SIZE)
        source,diagnostics = finish(provider)
    finally:
        if provider.poll() is None:
            provider.terminate()
            provider.wait()
    fetched = process_time_ns(),perf_counter_ns()
    m,table = d.load(raw,pin)
    loaded = process_time_ns(),perf_counter_ns()
    d.require(source["loaded"]==len(raw) and m==artifact["capacity"])
    workers = []
    trace = sha256()
    published = sha256()
    stop = Counter()
    states = []
    support = []
    words = Counter()
    try:
        workers.append(launch("directory",m or 0))
        for node in range(3):
            workers.append(launch("receiver",node))
        reader,writer = workers[0].stdout.fileno(),workers[0].stdin.fileno()
        for i in range(ATTEMPTS):
            z = (0,0,0,0)
            for t in range(13):
                order = d.request(table,z,t)
                if order is None:
                    break
                send(writer,order)
                reply = get(reader,1)
                z = d.advance(z,reply)
                trace.update(order+reply)
                support.append((order[0],reply[0]))
                words[reply[0]//5]+=1
            stop[t]+=1
            state = packet.encode(z,d.CAP,False)
            states.append(z)
            published.update(state)
            for w in workers[1:]:
                send(w.stdin.fileno(),state)
            if i==0:
                first = process_time_ns(),perf_counter_ns()
        sent = process_time_ns(),perf_counter_ns()
        summary = []
        for worker in workers:
            meta,size = finish(worker)
            diagnostics += size
            summary.append(meta)
    finally:
        for w in workers:
            if w.poll() is None:
                w.terminate()
                w.wait()
    ended = process_time_ns(),perf_counter_ns()
    # Include shutdown and child interpreter startup in a separate process-group timing.
    usage = getrusage(RUSAGE_CHILDREN)
    age = int(1e9*(usage.ru_utime+usage.ru_stime))
    remote = {}
    for name,item in zip(("source","directory","r0","r1","r2"),(source,*summary),strict=True):
        remote[name] = item.pop("work")
    received = summary[0]
    d.require(received["commands"]==trace.hexdigest())
    d.require(received["requests"]==len(support)==sum(k*v for k,v in stop.items()))
    scans = 0
    for j,(request,reply) in enumerate(support):
        offers = vector(j,m)
        ranks = d.ORDERS[request]
        idx = min(range(len(offers)),key=lambda index:ranks.index(offers[index]))
        d.require(response(j,idx,offers[idx])[0]==reply)
        scans += offers.index(ranks[0])+1 if ranks[0] in offers else len(offers)
    d.require(scans==received["visits"])
    for node,report in enumerate(summary[1:]):
        d.require(report["accepted"]==ATTEMPTS and report["stream"]==published.hexdigest())
        d.require(report["answers"]==oracle(node,states))
    checked = process_time_ns(),perf_counter_ns()
    times = {label:[e-a for a,e in zip(a0,e0,strict=True)] for label,a0,e0 in (
        ("fetch",start,fetched),("decode",fetched,loaded),("cold_first",loaded,first),
        ("later_send",first,sent),("drain",sent,ended),("validation",ended,checked))}
    times.update(children=remote,child_cpu_including_start=age,
                 coordinator_and_child_cpu=age+ended[0]-start[0],
                 wall_through_drain=ended[1]-start[1],diagnostic_bytes=diagnostics)
    results = dict(artifact=pin,catalog=m,requests=len(support),candidate_visits=scans,
                   words=dict(words),stopping=dict(stop),sessions=ATTEMPTS,
                   frames=dict(cold=len(raw),priorities=len(support),replies=len(support),
                               install=6*ATTEMPTS),checked_decisions=3*4*ATTEMPTS,
                   receipts=summary)
    return results,times


if __name__=="__main__":
    if len(sys.argv)==3:
        child(sys.argv[1],int(sys.argv[2]))
    else:
        d.require(len(sys.argv)==2)
        result,timing = consume()
        with Path(sys.argv[1]).open("x") as f:
            print(json.dumps(timing,sort_keys=True,indent=2),file=f)
        print(json.dumps(result,sort_keys=True,indent=2))
