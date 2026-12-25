"""Observe post-output economic utility in the actual Agentd test host. No release or publication."""
from collections import Counter
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import threading

from quarter_bare import HERE,Machine,book,check,digest,input_value,pattern,pin,loss
from sense_prepare import dump,put

LOCK="8cb9ada593caf33d461ee6714f5fe9591290a2c895690298df21839b17742196"
PACKET=struct.Struct("<4B16sqqh")


def take(conn,n):
    chunks=bytearray()
    while len(chunks)<n:
        frag=conn.recv(n-len(chunks))
        check(frag,"EOF")
        chunks+=frag
    return bytes(chunks)


class Scorer:
    def __init__(self,api,private):
        lock=HERE/"quarter_host_lock.json"
        check(digest(lock)==LOCK,"sample manifest")
        config=json.loads(lock.read_bytes())
        check(config["plan"]==digest(HERE/"QUARTER_HOST_PLAN.md") and digest(private)==config["sample"],"sample")
        self.cases=json.loads(private.read_bytes())
        check([x["id"] for x in self.cases]==config["ids"],"cohorts")
        self.api=api
        plan=book()
        self.routes=[pattern(api,x["record"],"combined",plan["groups"][i//2]["current"]) for i,x in enumerate(self.cases)]
        self.trace=bytearray()
        self.outcomes=[]
        self.tallies=[[] for _ in self.cases]
        self.accepted=0

    def exchange(self,conn):
        i=len(self.outcomes)
        case,j=divmod(i,8)
        x=self.cases[case]
        route=self.routes[case][j%4]
        if conn is not None:
            check(take(conn,2)==bytes([1,i]),"incoming order")
            conn.sendall(bytes([i,route]))
            check(take(conn,3)==bytes([2,i,route]),"matched physical output")
        # Only this measurement phase sees the paid value or the target.
        t=3+j
        history=x["values"][:t]
        parcel=struct.pack("<q",x["values"][t]) if route==3 else None
        answer=self.api.action(input_value(history,route),parcel)
        expected=(history[-1],history[-3],3*history[-1]-2*history[-2],x["values"][t])[route]
        check(answer==expected,"action")
        y=x["values"][t+1]
        scale=x["scale"]
        old=y-history[-1]
        actual=y-answer
        count=8*int(route==3)
        score=self.api.receipt(loss(old,scale),loss(actual,scale),route,count)
        k,n=divmod(scale[0],1024)
        check(1<=k<=4 and n==0,"scale")
        frame=PACKET.pack(i,route,count,k,scale[1].to_bytes(16,"little"),old,actual,score)
        if conn is not None:
            conn.sendall(frame)
            check(take(conn,2)==bytes([3,i]),"receipt")
            check(struct.unpack("<q",take(conn,8))[0]==score*(1<<21),"signed Q32 readback")
            check(not conn.recv(1),"trailing receipt")
            conn.sendall(bytes([i,route]))
            self.accepted+=1
        self.trace+=frame
        self.outcomes.append(score)
        self.tallies[case].append((score,loss(actual,scale),route))

    def result(self):
        check(len(self.outcomes)==128,"count")
        for entries,case in zip(self.tallies,self.cases,strict=True):
            net=sum(v for v,_,_ in entries)
            errors=sum(v for _,v,_ in entries)
            paid=sum(r==3 for _,_,r in entries)
            code=sum(r<<(2*j) for j,(_,_,r) in enumerate(entries))
            check([net,errors,paid,code]==case["expected"],"full panel agreement")
        routes=Counter(r for group in self.tallies for _,_,r in group)
        values=self.outcomes
        ok=0<routes[3]<128 and min(values)<0<max(values) and 0 in values
        return dict(routes=dict(routes),paid_bytes=8*routes[3],net=sum(values),low=min(values),high=max(values),
                    positive=sum(v>0 for v in values),zero=values.count(0),negative=sum(v<0 for v in values),
                    matched=len(values),coverage=ok,per_case=[sum(v for v,_,_ in entries) for entries in self.tallies],
                    submit_bytes=len(self.trace),trace=pin(self.trace),manifest=LOCK,adapter=digest(HERE/"quarter_bare.py"),
                    calls=dict(self.api.calls),source=digest(Path(__file__)))


def service(scorer,crate):
    errors=[]
    stop=threading.Event()
    with tempfile.TemporaryDirectory(prefix="q7-") as folder,socket.socket(socket.AF_UNIX) as server:
        path=str(Path(folder).resolve()/"price")
        server.bind(path)
        server.listen(4)
        server.settimeout(.25)
        def serve():
            while not stop.is_set():
                try:
                    sock,_=server.accept()
                except TimeoutError:
                    continue
                try:
                    with sock:
                        sock.settimeout(20)
                        scorer.exchange(sock)
                except Exception as e:
                    errors.append(type(e).__name__)
                    return
        worker=threading.Thread(target=serve)
        worker.start()
        try:
            env=dict(os.environ)
            env["HEPTA_TEST_QUARTER_SOCKET"]=path
            env.pop("HEPTA_TEST_QUARTER_GROUP",None)
            proc=subprocess.run(["just","test","-p","codex-hepta-agentd","--locked"],env=env,cwd=crate)
        finally:
            stop.set()
            worker.join()
            print("readbacks",scorer.accepted,"errors",errors,file=sys.stderr,flush=True)
    check(proc.returncode==0 and not errors and scorer.accepted==128,"all signed records")


def run(old,new,private,dest,*extra):
    api=Machine(old,new)
    try:
        scorer=Scorer(api,private)
        if extra:
            crate,reference=extra
            service(scorer,crate)
            result=scorer.result()
            check(dump(result)==reference.read_bytes(),"host and numerical checks")
            put(dest,dump(dict(economic=result,accepted=scorer.accepted,production=False,authority=False)))
        else:
            for _ in range(128):
                scorer.exchange(None)
            put(dest,dump(scorer.result()))
    finally:
        api.close()


if __name__=="__main__":
    run(*(Path(s).resolve() for s in sys.argv[1:]))
