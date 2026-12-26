"""Forty-eight local processes. The next event cannot be delivered until each client commits its choice."""
from collections import Counter,defaultdict
from contextlib import contextmanager
from itertools import combinations
import json
import multiprocessing as mp
from pathlib import Path
import resource
import sys
from time import perf_counter_ns,process_time_ns

import numpy as np

from ..student_teacher_predictable import train as t
from . import agent as a

x,r,check = a.x,a.r,a.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","agent.py","test_agent.py","live.py","test_live.py",
         "../student_teacher_predictable/selection.json","../student_teacher_predictable/router.py",
         "../student_teacher_predictable/arms.py","../student_teacher_predictable/train.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def child(me,links,controls):
    for j,peers in links.items():
        if j!=me:
            for endpoint in peers.values():
                endpoint.close()
    for j,(host,worker) in enumerate(controls):
        host.close()
        if j!=me:
            worker.close()
    control = controls[me][1]
    agent = a.Member(me,links[me])
    start = process_time_ns()
    try:
        while True:
            msg = control.recv_bytes(256)
            if msg==a.EXIT:
                check(agent.pair is None)
                peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
                control.send_bytes(a.BILL.pack(*agent.sent,*agent.cpu,process_time_ns()-start,peak))
                return
            control.send_bytes(agent.handle(msg))
    finally:
        for endpoint in links[me].values():
            endpoint.close()
        control.close()


class Network:
    def __init__(self):
        self.channels,self.tasks = [],[]
        self.wire = defaultdict(Counter)
        self.duration = Counter()

    @contextmanager
    def launch(self):
        check(sys.byteorder=="little")
        ctx = mp.get_context("fork")
        links = {i:{} for i in a.ALL}
        for i,j in combinations(a.ALL,2):
            links[i][j],links[j][i] = ctx.Pipe()
        controls = [ctx.Pipe() for _ in a.ALL]
        self.channels = [host for host,worker in controls]
        try:
            for i in a.ALL:
                task = ctx.Process(target=child,args=(i,links,controls))
                task.start()
                self.tasks.append(task)
            for peers in links.values():
                for link in peers.values():
                    link.close()
            for host,worker in controls:
                worker.close()
            yield
            for user in self.tasks:
                user.join(30)
                check(user.exitcode==0)
        finally:
            for user in self.tasks:
                if user.is_alive():
                    user.terminate()
                    user.join(15)
            for host,worker in controls:
                host.close()
                worker.close()

    def ask(self,role,commands,capacity):
        check(len(commands)==a.P)
        start = perf_counter_ns()
        for link,msg in zip(self.channels,commands,strict=True):
            link.send_bytes(msg)
        replies = []
        for link in self.channels:
            if not link.poll(60):
                raise TimeoutError("client response missing")
            replies.append(link.recv_bytes(capacity))
        self.duration[role] += perf_counter_ns()-start
        self.wire[role].update(sent=sum(map(len,commands)),received=sum(map(len,replies)),
                               requests=a.P,answers=a.P,framing=8*a.P)
        return replies

    def same(self,role,msg,capacity):
        return self.ask(role,[msg]*a.P,capacity)

    def close(self,sessions):
        reports = self.same("exit",a.EXIT,a.BILL.size)
        booked = np.array([a.BILL.unpack(v) for v in reports],dtype=np.int64)
        check((booked[:,:2]==(a.P-1)*sessions).all())
        sent = int(booked[:,0].sum())
        payload = sent*r.BYTES
        wire = dict(processes=len(self.tasks),edges=sum(range(a.P)),control=self.wire,
                    per_direction=dict(records=sent,payload=payload,framing=sent*4,
                                       one_owner_payload=payload//a.P,one_owner_received=payload//a.P))
        counts = dict(fwd_cpu_ns=int(booked[:,2].sum()),rev_cpu_ns=int(booked[:,3].sum()),
                      worker_cpu_ns=int(booked[:,4].sum()),max_worker_cpu_ns=int(booked[:,4].max()),
                      peak_worker_bytes=int(booked[:,5].max()),wall_by_request_ns=self.duration)
        return wire,counts


def readiness(rows,ordinal,choices):
    check(len(rows)==a.P)
    for j,msg in enumerate(rows):
        next_step,direct,reverse = a.READY.unpack(msg)
        check(next_step==ordinal and direct==reverse and max(direct)<a.K)
        choices[j,:,ordinal-1] = np.frombuffer(direct,dtype=np.uint8)


def replay(net,ordinal,raw,communities,permutation):
    check(len(raw)==a.N*a.P and len(communities)==len(permutation)==a.P)
    begin = a.ENROLL+bytes([ordinal,1])+bytes(communities)+bytes(permutation)
    selected = np.zeros((a.P,a.M,a.N),dtype=np.uint8)
    ready = net.same("grant",begin,a.READY.size)
    for step in range(1,a.N+1):
        # No access to this event's symbols until every prior response is checked.
        readiness(ready,step,selected)
        commands = [a.STEP.pack(a.EVENT,step,raw[j*a.N+step-1]) for j in a.ALL]
        ready = net.ask("event",commands,a.READY.size)
        if step==a.B:
            check(ready==[a.NEED]*a.P)
            check(net.same("forward",a.FWD,1)==[a.YES]*a.P)
            ready = net.same("reverse",a.REV,a.READY.size)
    check(ready==[a.DONE]*a.P)
    replies = net.same("read",a.READ,a.FINAL)
    check(net.same("revoke",a.CLEAR,1)==[a.YES]*a.P)
    check(net.same("closed",a.READ,1)==[a.NO]*a.P)
    scores = np.empty((a.P,a.M,a.N),dtype=np.int64)
    first = np.empty((a.P,a.M),dtype=np.int64)
    for j,data in enumerate(replies):
        first[j] = a.STOPS.unpack_from(data)
        scores[j] = np.frombuffer(data,dtype="<i8",offset=a.STOPS.size).reshape(a.M,a.N)
    crossed = scores>x.TARGET
    check((np.where(crossed.any(axis=2),1+crossed.argmax(axis=2),0)==first).all())
    return {name:dict(first=first[:,k].tolist(),
                      choices=x.digest(selected[:,k].tobytes()),scores=x.digest(scores[:,k].tobytes()),
                      all_steps=np.bincount(selected[:,k].ravel(),minlength=a.K).tolist(),
                      first_after=np.bincount(selected[:,k,a.B],minlength=a.K).tolist())
            for k,name in enumerate(a.METHODS)}


def inputs(trial,name,index,lookup):
    parameters,community,random = t.design(trial,name,index)
    data = bytearray()
    for i,(rate,size) in enumerate(parameters):
        rng = t.generator(trial,name,index,"events",i)
        actor = t.generator(trial,name,index,"teacher",i).randrange(x.b.N)
        for step in range(a.N):
            sample = t.panel.draw(rng,rate,size)
            event = lookup[sample][actor][0]
            data.append(event)
            actor = (actor+1+event)%x.b.N
    return bytes(data),community,random


def run():
    start = x.source.timestamp()
    net = Network()
    with net.launch():
        launched = x.source.timestamp()
        files = identity()
        trial,seed = t.seed()
        previous = json.loads((t.HERE/"selection.json").read_bytes())
        check(previous["files"]==t.identity() and previous["seed"]==seed)
        verified,lookup = x.source.cert.build()
        check(json.loads(json.dumps(verified))==json.loads((x.source.HERE/"certificate.json").read_bytes()))
        built = x.source.timestamp()
        matched = []
        for name in t.CONDITIONS:
            for index,session in enumerate(previous["panels"][name]):
                data,membership,order = inputs(trial,name,index,lookup)
                target = session["selected"]
                check(x.digest(data)==target["input"])
                record = replay(net,len(matched),data,membership,order)
                check(record==target["records"])
                matched.append(x.digest(json.dumps(record,sort_keys=True).encode()))
        check(len(matched)==len(t.CONDITIONS)*t.PANELS)
        wire,metrics = net.close(len(matched))
    check(files==identity())
    stop = x.source.timestamp()
    for label,u,v in (("all",start,stop),("launch",start,launched),("source",launched,built),("trial",built,stop)):
        metrics[label] = x.source.interval(u,v)
    return dict(files=files,verified=matched,methods=list(a.METHODS),traffic=wire,
                states=len(matched)*a.P*a.M*a.N),metrics


if __name__=="__main__":
    report,times = run()
    with Path(sys.argv[1]).open("x") as handle:
        print(json.dumps(times,sort_keys=True,indent=2),file=handle)
    print(json.dumps(report,sort_keys=True,indent=2))
