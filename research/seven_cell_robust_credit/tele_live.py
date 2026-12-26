"""Drive two priced Agentd iterations, with observation outcomes revealed after action binding."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import selectors
import socket
import struct
import subprocess
import sys
import tempfile
import threading

from agentd_hia import ONE,PIN,mapped
from priced_supervise import Assessor,expected
from quarter_bare import mapped as link
from sense_prepare import HERE,check,digest,dump,pin,put

LOCK = "7a0df225220b0140cdf6ea73eed8f9e5aaa5baee7767fd6ca80ce025da2338d8"
SLOTS = ((0,0,1),(1,2,3),(2,4),(5,8,9),(3,5,6),(4,7))


def visit(next_action,route,respond):
    """Policy has only a route and a paid observation channel."""
    line = card = 0
    if route==3:
        line,card = respond(32),respond(33)
        return 16 if line==3 or card==2 else (12 if line==2 else 0)
    for _ in range(4):
        action = next_action(route,line,card)
        if action in (0,12,16):
            return action
        if action==32:
            line = respond(32)
        elif action in {33,34}:
            card = respond(action)
        else:
            raise ValueError("bad HIA action")
    raise ValueError("too many requests")


def serve_case(next_action,sample,route):
    line,first,final,width,gold = sample
    calls = []
    def reveal(code):
        check(code not in calls and len(calls)<3,"duplicate request")
        if code==34:
            check(33 in calls and first==3 and final in (1,2),"not available")
        calls.append(code)
        return {32:line,33:first,34:final}[code]
    output = visit(next_action,route,reveal)
    price = 64+64*width*(32 in calls)+64*(33 in calls)+320*(34 in calls)
    check(output in (0,12,16) and gold in (0,12,16),"disjoint action sets")
    score = 10000*int(output==gold)-price
    return [output,calls,score]


class Live(Assessor):
    def __init__(self,cases,routes,ops):
        # No expected trajectory or reward is computed in advance.
        self.cases,self.routes,self.ops = cases,routes,ops
        self.total = Counter()
        self.events,self.errors,self.gains,self.realized = [],[],[],[]
        self.used = self.slot = 0
        self.queue = []
        self.pending = None
        self.report = None

    def exchange(self,tag,buf):
        check(self.report is None and not self.errors,"closed")
        if tag=="gate":
            frame = stage,old,new = struct.unpack("<Bqq",buf)
            check(stage in (1,2,3) and 0<=old<=ONE and 0<=new<=ONE,"gate")
            value = self.ops["lineage_pick"](ONE-old,0,ONE-new,0,0)
            check(value==int(new>old),"strict decision")
            out = bytes((stage,value))
            self.total[("","predict","evaluate","recover")[stage]] += 1
        else:
            frame = stage,index,action,arg = struct.unpack("<BBBq",buf)
            check(tag=="case" and action in (0,1) and stage in (1,2,3,4),"frame")
            value = 2
            if stage==1:
                check(self.slot<6 and not self.queue and not self.pending,"commit order")
                point,*seq = SLOTS[self.slot]
                check(index==point and (arg==2 if len(seq)==1 else arg in (0,1)),"slot")
                self.queue = list(zip(seq,[action] if arg==2 else [action,arg],strict=True))
                self.slot += 1
            elif stage==2:
                check(self.queue and not self.pending and arg==2,"scoring")
                check(self.queue.pop(0)==(index,action),"bound action")
                task = self.cases[self.slot-1]
                played = serve_case(self.ops["tele_next"],task,self.routes[action])
                counter = serve_case(self.ops["tele_next"],task,self.routes[1-action])
                raw = (2*action-1)*(played[2]-counter[2])
                check(raw%16==0 and -1088<=raw//16<=960,"lossless pricing")
                value = raw//16
                if self.slot>len(self.gains):
                    self.gains.append(value)
                check(self.gains[-1]==value,"same task")
                self.pending = index,action,(2048+(2*action-1)*value)<<20
                self.realized.append([self.slot-1,action,played,counter])
            elif stage==3:
                check(self.pending==(index,action,arg),"receipt")
                self.pending = None
            else:
                check(self.slot==6 and not self.queue and not self.pending and index==0 and arg in (0,1),"cold")
                # The last recovered bit, returned by a new Rust process, drives a seventh task.
                self.report = serve_case(self.ops["tele_next"],self.cases[6],self.routes[arg])
            self.total[("","commit","scored","acknowledged","reopened")[stage]] += 1
            out = struct.pack("<BBq",stage,index,value)
        self.events.append((tag,frame,value))
        self.used += 1
        return out

    def result(self):
        check(not self.errors and self.report is not None,"incomplete")
        reference,record = expected(self.gains)
        check(self.events==reference,"independent event replay")
        return dict(host=dict(record,counts=dict(self.total)),cold=self.report,
                    effects=pin(dump(self.realized)),trace=pin(dump(self.events)))


def exercise(crate,judge,tag):
    with tempfile.TemporaryDirectory(prefix="held-") as tmp,selectors.DefaultSelector() as group:
        path = Path(tmp)
        env = dict(os.environ)
        env.pop("HEPTA_TERMINAL_FIT_RESTART",None)
        env["HEPTA_TEST_PAIR_COUNT"] = "1"
        sockets = []
        for name,field in [("case","HEPTA_TEST_DELAYED_SCORE"),("gate","HEPTA_TEST_HIA_SCORE_SOCKET")]:
            listener = socket.socket(socket.AF_UNIX)
            sockets.append(listener)
            listener.bind(str(path/name))
            listener.listen(4)
            group.register(listener,selectors.EVENT_READ,name)
            env[field] = str(path/name)
        stop = threading.Event()
        worker = threading.Thread(target=judge.serve,args=(group,stop),daemon=True)
        worker.start()
        try:
            test = subprocess.run(["just","test","-p","codex-hepta-agentd","--locked",
                                   "--test","priced","--retries","0"],cwd=crate,env=env,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        finally:
            stop.set()
            worker.join(timeout=5)
            for s in sockets:
                s.close()
        if test.returncode or judge.errors or judge.report is None:
            sys.stderr.buffer.write(test.stdout)
            raise ValueError((tag,test.returncode,judge.used,judge.errors))
        check(re.search(rb"1 test[s]? run: 1 passed",test.stdout),"no test evidence")
        return judge.result()


def run(crate,hia,tele,payload,output,limit):
    check(digest(payload)==json.loads((HERE/"tele_tapes.json").read_bytes())["inputs"],"fixed cases")
    data = json.loads(payload.read_bytes())
    owned = []
    try:
        ops = mapped(hia,owned)
        ops.update(link(tele,LOCK,"tele",owned))
        records = []
        paths = [(i,j) for i in range(6) for j in range(8)]
        check(1<=limit<=len(paths),"trial count")
        for i,j in paths[:limit]:
            judge = Live(data["bundle"][i],data["alternatives"][j],ops)
            records.append(exercise(crate,judge,(i,j)))
            print("completed",i,j,flush=True)
        put(output,dump(dict(terminal=PIN,controller=LOCK,source=digest(HERE/"tele_live.py"),
               input=digest(payload),records=records)))
    finally:
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:6]),int(sys.argv[6]))
