"""Construct public simulation frames, check every relay, retain only aggregate receipts."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np

import cue as c
import cue_bits as b
import cue_worker as w

HERE = Path(__file__).resolve().parent
ROLES = range(4)


def own(role):
    return list(range(role,16,4))


def pack(data):
    buf = np.stack(data).astype("<u2").tobytes()
    return base64.b64encode(zlib.compress(buf,9)).decode()


def prepare():
    history = [[] for _ in ROLES]
    service = [[] for _ in ROLES]
    train = []
    current = []
    for z in range(8):
        groups,_,pairs = b.training(z)
        for n,y in pairs:
            train.append((n,y))
            for i in range(16):
                history[i%4].append(np.stack((n[:,i],y[:,i]),axis=-1))
        for case in c.CASES:
            n,y,_,_ = c.deployment(z,groups,case)
            # Use just the very first sequence, keeping its two integers per epoch.
            current.append(c.increments(n[:1],y[:1]))
            for i in range(16):
                service[i%4].append(np.stack((n[0,i],y[0,i]),axis=-1))
    inputs = [dict(mode="A",role=i,history=pack(history[i]),service=pack(service[i])) for i in ROLES]
    return inputs,train,current


def script(packet):
    worker = (HERE/"cue_worker.py").read_text()
    return (worker+"\nprint(execute("+repr(packet)+"))\n").encode()


def generate(folder,packets):
    for p in packets:
        path = folder/(p["mode"]+str(p["role"])+".py")
        content = script(p)
        if path.exists():
            c.check(path.read_bytes()==content,"staged drift")
        else:
            path.write_bytes(content)


def received(folder,requests,receipts):
    values = []
    for p in requests:
        key = p["mode"]+str(p["role"])
        inp = (folder/(key+".py")).read_bytes()
        out = (folder/(key+".json")).read_bytes()
        c.check(inp==script(p),"source altered")
        response = json.loads(out)
        c.check(response["input"]==w.identity(p) and response["cpu_ns"]>0,"request")
        c.check(response["output"]==w.work(p),"role result")
        receipts[key] = dict(stage=p["mode"],role=p["role"],stdin=len(inp),stdout=len(out),
                             cpu_ns=response["cpu_ns"],request=w.identity(p),
                             result=w.identity(response["output"]),script=sha256(inp).hexdigest())
        values.append(response["output"])
    return values


def route(traces,training,current):
    history = [[traces[i%4]["sketch"][4*j+i//4] for i in range(16)] for j in range(16)]
    hints = [[traces[i%4]["hints"][4*j+i//4] for i in range(16)] for j in range(48)]
    for z,(n,y) in enumerate(training):
        a = 4096*y-3624*n
        high = np.packbits((48*a>a.sum(axis=0)).T,axis=1,bitorder="little")
        c.check(history[z]==[int.from_bytes(t.tobytes(),"little") for t in high],"training summary")
    for z,score in enumerate(current):
        pos = np.packbits(score[0]>0,axis=1,bitorder="little")
        c.check(hints[z]==[t.tobytes()[::-1].hex() for t in pos],"service summary")
    return [dict(mode="B",role=i,sketch=history) for i in ROLES],hints


def assignment(outputs,training,packets,hints):
    edges = [[outputs[i%4][4*j+i//4] for i in range(16)] for j in range(16)]
    c.check(edges==[b.adjacency(n,y) for n,y in training],"ordered edges")
    tasks = []
    for role in ROLES:
        rows = []
        for level in range(2):
            for j,case in enumerate(hints):
                for i in own(role):
                    rows.append([case[k] for k in edges[2*(j//6)+level][i]])
        tasks.append(dict(mode="C",role=role,selected=rows,service=packets[role]["service"]))
    return tasks,edges


def review(reply,current,links):
    seen = remote = alerts = 0
    for level in range(2):
        for j,score in enumerate(current):
            graph = links[2*(j//6)+level]
            peer = c.peer_sum(np.where(score>0,1,-1),graph)
            ref = b.monitor(score,peer)[0]
            obs = [reply[i%4][level*192+j*4+i//4] for i in range(16)]
            c.check(ref.tolist()==obs,"alarm mismatch")
            seen += 16
            alerts += sum(v<=128 for v in obs)
            remote += sum(k%4!=i%4 for i,row in enumerate(graph) for k in row)
    return dict(alert_checks=seen,issued=alerts,logical_directed=seen*3,
                other_device_edges=remote,training_masks=16*16,outgoing=16*16*3)


def stage(folder,phase):
    ledger = {}
    a,train,current = prepare()
    generate(folder,a)
    if phase=="A":
        return
    second,hints = route(received(folder,a,ledger),train,current)
    generate(folder,second)
    if phase=="B":
        return
    third,links = assignment(received(folder,second,ledger),train,a,hints)
    generate(folder,third)
    if phase=="C":
        return
    c.check(phase=="check","phase")
    results = review(received(folder,third,ledger),current,links)
    return dict(phases=ledger,verified=results,production=False)


if __name__=="__main__":
    t = stage(Path(sys.argv[1]),sys.argv[2])
    if t is not None:
        print(json.dumps(t,sort_keys=True,separators=(",",":")))
