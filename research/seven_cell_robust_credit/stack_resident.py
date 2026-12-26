"""One trusted numerical worker per lineage, with a deliberate lost reply in each window.

Only the parent owns the Rust channel. Workers receive exactly an ordered read or
an already confirmed ledger row, never the socket or a new purchase capability.
"""
from collections import Counter
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import tempfile

from quarter_live import service
from signed_host import Panel
from signed_learn import exchange
from stack_host import EXPECTED,descriptor
from stack_live import Stack
from stack_resume import Confirmed,settle
from sense_prepare import HERE,check,digest,pin,dump,put

CUTS=(1,3,4,7,8,10,14,15)
LOST=71
MODULE="a50348d576194bf314b791f1c8cfa3edee934256e6da01c5272dfd3746d70e44"


def preflight(folder):
    check(digest(HERE/"stack_resume.py")==MODULE,"recovery code")
    api=Stack(folder)
    check(api.inventory==descriptor(),"runtime")
    return api


def worker(folder,root,subject):
    api=preflight(folder)
    try:
        for raw in sys.stdin.buffer:
            count,head,data,fail=json.loads(raw)
            check(type(fail) is bool and type(count) is int and type(data) is str,"wire")
            payload=bytes.fromhex(data)
            api.calls.clear()
            if payload:
                op,s=settle(api,root,Confirmed(subject,count,head,payload))
                if fail:
                    check(op=="append","cut after publication")
                    os._exit(LOST)
            else:
                check(not fail,"read must return")
                op="restore"
                s=exchange(api,root,subject,count,head,"read",b"")
            sys.stdout.buffer.write(dump(dict(op=op,state=s,calls=dict(api.calls),package=api.lock)))
            sys.stdout.buffer.flush()
    finally:
        api.close()


class Active(Panel):
    proc=None
    owner=None

    def launch(self,subject):
        check(self.proc is None,"overlapping workers")
        root=self.folder/str(subject)
        command=[sys.executable,"-B","-E","-s","-S",HERE/"stack_resident.py","worker",self.libs,root,str(subject)]
        self.proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=root,close_fds=True)
        self.owner=subject
        self.history["starts"]+=1

    def stop(self,expected=0):
        if self.proc is None:
            return
        proc=self.proc
        self.proc=None
        try:
            proc.stdin.close()
            check(proc.wait(timeout=3)==expected and not proc.stdout.read(1),"worker termination")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdout.close()

    def send(self,subject,count,head,payload,interrupt):
        if self.proc is None:
            self.launch(subject)
        check(subject==self.owner,"one subject only")
        p=self.proc
        message=dump([count,head,payload.hex(),interrupt])
        p.stdin.write(message)
        p.stdin.flush()
        with selectors.DefaultSelector() as events:
            events.register(p.stdout,selectors.EVENT_READ)
            check(bool(events.select(4)),"worker response")
        reply=p.stdout.readline(8192)
        if interrupt:
            check(not reply,"reply expected to be missing")
            self.stop(LOST)
            self.history["interrupted"]+=1
            # Repeat only the local transition with the exact original confirmed bytes.
            return self.send(subject,count,head,payload,False)
        check(reply.endswith(b"\n"),"complete response")
        info=json.loads(reply)
        check(info["package"]==self.api.lock,"same package")
        self.history[info["op"]]+=1
        self.replayed.update(info["calls"])
        return info

    def call(self,subject,count,head,payload=b""):
        if not count and not payload:
            check(self.proc is None,"window start")
            (self.folder/str(subject)).mkdir(mode=0o700)
        if count==16:
            check(not payload,"terminal read")
            self.stop()
        cut=bool(payload) and count==CUTS[len(self.scores)//16]
        result=self.send(subject,count,head,payload,cut)
        expected="read" if cut else "append" if payload else "restore"
        check(result["op"]==expected,"new or existing transition")
        if count==16:
            self.stop()
        self.invocations["append" if payload else "read"]+=1
        s=result["state"]
        check(s["subject"]==subject and s["steps"]==count+int(bool(payload)),"returned state")
        if not payload:
            check(s["head"]==head,"caller witness")
        return s


def run(folder,sample,out,*extra):
    api=preflight(folder)
    try:
        with tempfile.TemporaryDirectory(prefix="resident-") as work:
            test=Active(api,folder,sample,Path(work))
            test.history=Counter()
            try:
                if extra:
                    (crate,)=extra
                    service(test,crate)
                else:
                    for _ in range(128):
                        test.exchange(None)
            finally:
                test.stop()
            actual=test.result()
            original=(HERE/"signed_expected.json").read_bytes()
            check(pin(original)==EXPECTED,"original cold measurement")
            reference=json.loads(original)
            # A call is now an exchange with a reusable process, not a fresh process.
            check(actual.pop("processes")==reference.pop("processes")==dict(read=136,append=128),"logical calls")
            calls=actual.pop("learner")
            reference.pop("learner")
            check(actual==reference,"all prices, terminal states, chain and ordering")
            check(test.history==dict(starts=24,interrupted=8,read=8,append=120,restore=136),"recovery actions")
            summary=dict(cuts=list(CUTS),package=api.lock,confirmed_transitions=128,logical_reads=136,
                         observed_worker_calls=calls,history=dict(test.history),original=EXPECTED,
                         terminal=pin(dump(actual)),trace=actual["trace"],counts=actual["counts"],
                         source=digest(Path(__file__)),recovery=MODULE)
            put(out,dump(dict(result=summary,accepted=test.accepted,agentd=bool(extra),production=False,authority=False)))
    finally:
        api.close()


if __name__=="__main__":
    if sys.argv[1]=="worker":
        worker(Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]))
    else:
        run(*map(lambda x:Path(x).resolve(),sys.argv[1:]))
