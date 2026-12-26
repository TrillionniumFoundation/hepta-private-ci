"""Only ordered commitments and observed scores are passed to the Rust fixture."""
from collections import Counter
from itertools import product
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

from agentd_hia import ONE,PIN,check,decide,mapped


def expected(outcomes):
    """Build a separate scalar trace. The protocol checks the real trace against each step."""
    check(5<=len(outcomes)<=8 and all(type(y) is int and y in (0,1) for y in outcomes),"labels")
    stream,history,used,selection = [],[],[],[]
    def commit(slot,a,b=2):
        stream.append(("case",(1,slot,a,b),2))
    def record(kind,point,a):
        value = int(a==outcomes[kind])
        stream.append(("case",(2,point,a,2),value))
        stream.append(("case",(3,point,a,value),2))
        history.append((a,value))
        return value
    def scores():
        counts = [0,0]
        hits = [0,0]
        for a,v in history:
            hits[a] += v
            counts[a] += 1
        return tuple((h*ONE+n//2)//n for h,n in zip(hits,counts,strict=True))
    def gate(stage,pair):
        result = int(pair[1]>pair[0])
        stream.append(("gate",(stage,*pair),result))
        return result
    commit(0,1,0)
    record(0,0,1)
    record(0,1,0)
    k = len(outcomes)-5
    current = None
    decisions = []
    fit_lengths = []
    for j in range(2):
        if j:
            for i in range(k):
                commit(5+i,1,0)
                record(3+i,8+2*i,1)
                record(3+i,9+2*i,0)
        fit_lengths.append(len(history))
        previous = gate(1,current) if current else 0
        proposal = scores()
        action = gate(1,proposal)
        slot = 1+2*j
        offset = 2+3*j
        commit(slot,action,previous)
        label = slot+(k if j else 0)
        a = record(label,offset,action)
        b = record(label,offset+1,previous)
        accepted = gate(2,(b*ONE,a*ONE))
        selection.append(accepted)
        if accepted:
            current = proposal
            use = gate(1,current)
        else:
            use = previous
        used.append(use)
        commit(slot+1,use)
        result = record(label+1,offset+2,use)
        decisions.append([action,previous,a,b,accepted,use,result])
    next_index = 0
    for j,status in enumerate(selection):
        if status:
            prior = history
            history = history[:fit_lengths[j]]
            next_index = gate(3,scores())
            history = prior
        check(next_index==used[j],"memory")
    stream.append(("case",(4,0,*used),2))
    return stream,dict(rounds=decisions,scores=[x[1] for x in history],actions=[x[0] for x in history],
                       adopted=selection,recovered=used)


class Assessor:
    def __init__(self,target,ops):
        self.target,self.report = expected(target)
        self.ops = ops
        self.total = Counter()
        self.used = 0
        self.errors = []

    def exchange(self,tag,buf):
        check(not self.errors and self.used<len(self.target),"closed")
        name,frame,answer = self.target[self.used]
        check(tag==name,"unexpected channel")
        received = struct.unpack("<Bqq" if tag=="gate" else "<4B",buf)
        check(frame==received,"unexpected event")
        if tag=="gate":
            check(decide(self.ops,*frame)==answer,"independent arithmetic")
            self.total[("","predict","evaluate","recover")[frame[0]]] += 1
            data = bytes((frame[0],answer))
        else:
            self.total[("","commit","scored","acknowledged","reopened")[frame[0]]] += 1
            data = bytes((*frame[:2],answer))
        self.used += 1
        return data

    def serve(self,listeners,stop):
        while not stop.is_set():
            for key,_ in listeners.select(0.05):
                try:
                    client,_ = key.fileobj.accept()
                    with client:
                        client.settimeout(2)
                        raw = bytearray()
                        while len(raw)<18:
                            part = client.recv(18-len(raw))
                            if not part:
                                break
                            raw.extend(part)
                        client.sendall(self.exchange(key.data,raw))
                except Exception as error:
                    self.errors.append((self.used,type(error).__name__))
                    return

    def result(self):
        check(not self.errors and self.used==len(self.target),"missing observations")
        return dict(self.report,counts=dict(self.total))


def exercise(crate,ops,labels,tag):
    judge = Assessor(labels,ops)
    with tempfile.TemporaryDirectory(prefix="held-") as tmp,selectors.DefaultSelector() as group:
        path = Path(tmp)
        env = dict(os.environ)
        env.pop("HEPTA_TERMINAL_FIT_RESTART",None)
        env["HEPTA_TEST_PAIR_COUNT"] = str(len(labels)-5)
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
                                   "--test","withheld","--retries","0"],cwd=crate,env=env,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        finally:
            stop.set()
            worker.join(timeout=5)
            for s in sockets:
                s.close()
        if test.returncode or judge.errors or judge.used!=len(judge.target):
            sys.stderr.buffer.write(test.stdout)
            raise ValueError((tag,test.returncode,judge.used,judge.errors))
        check(re.search(rb"1 test[s]? run: 1 passed",test.stdout),"no test evidence")
        return judge.result()


def inspect(crate,hia,source,output):
    check(not output.exists(),"immutable result")
    if str(source)=="grid":
        rows = [list(y) for y in product(range(2),repeat=5)]
    elif str(source) in ("grid1","grid2","grid3"):
        rows = [list(y) for y in product(range(2),repeat=5+int(str(source)[-1]))]
    elif str(source)=="limits":
        rows = [[1,1,r]+[0]*k+[0,0] for r in range(2) for k in range(4)]
    elif str(source)=="sample":
        rows = [[1,1,0,0,1],[0,0,1,1,0]]
    else:
        rows = json.loads(source.read_bytes())
        check(len(rows)==7,"all external series")
    descriptors = []
    try:
        ops = mapped(hia,descriptors)
        records = []
        for i,labels in enumerate(rows):
            records.append(exercise(crate,ops,labels,i))
            print("completed",i+1,flush=True)
        summary = dict(package=PIN,records=records)
        with output.open("x") as stream:
            json.dump(summary,stream,sort_keys=True,separators=(",",":"))
            stream.write("\n")
    finally:
        for fd in descriptors:
            os.close(fd)


if __name__=="__main__":
    inspect(*map(Path,sys.argv[1:]))
