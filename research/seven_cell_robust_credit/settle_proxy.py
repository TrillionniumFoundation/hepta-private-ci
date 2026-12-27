"""Keep the Rust client connected while individual scoring children restart."""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
import sys

from cache_tasks import HERE,encoded,require
from settle_store import CRASH,STEPS,form

FAULTS = {0:"written",1:"intent",6:"committed",7:"written",8:"intent",16:"committed"}


class Scorer:
    def __init__(self,folder,pin):
        self.args = [sys.executable,"-B","-S",HERE/"settle_store.py","serve",folder,pin]
        self.worker = None
        self.launched = 0

    def open(self):
        require(self.worker is None,"previous child")
        self.worker = subprocess.Popen(self.args,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.launched += 1

    def close(self,code=0):
        if self.worker is None:
            return
        worker = self.worker
        try:
            worker.stdin.close()
            status = worker.wait(timeout=15)
            require(status==code and worker.stdout.read()==b"","child exit")
        finally:
            if worker.poll() is None:
                worker.kill()
                worker.wait(timeout=15)
            worker.stdout.close()
            self.worker = None

    def ask(self,index,line,stop):
        if self.worker is None:
            self.open()
        self.worker.stdin.write(encoded([index,line,stop]))
        self.worker.stdin.flush()
        result = self.worker.stdout.readline(512)
        if stop:
            require(result==b"","unexpected answer")
            self.close(CRASH[stop])
            return self.ask(index,line,"")
        require(result.endswith(b"\n"),"missing answer")
        action,hit,status = json.loads(result)
        require(action==line and type(hit)==int and hit in (0,1),"response")
        return hit,status


def session(stream,slot,ids,scorers,fault,transcript,*,observed=False):
    def receive():
        data = stream.readline(256)
        require(data.endswith(b"\n") and len(data)<256,"line")
        transcript.update(data)
        return data[:-1].decode("ascii")
    def send(payload):
        data = encoded(payload)
        transcript.update(data)
        stream.write(data)
        stream.flush()
    require(receive()==f"I {slot}","assignment")
    send(ids[slot])
    record = []
    for phase,steps in STEPS.items():
        for seq in steps:
            line = receive()
            prefix = form(ids,slot,seq)
            word = line.rsplit(" ",1)[-1]
            require(word in ("read","abstain") and line==prefix+word,"request")
            index = slot*len(steps)+seq-steps.start
            stop = FAULTS.get(seq,"") if fault else ""
            hit,status = scorers[phase].ask(index,line,stop)
            require(status==("cached" if stop=="committed" else "new"),"retry type")
            record.append([word,hit,stop,status])
            send([line,str(hit)])
    footer = receive()
    parts = footer.split(" ")
    require(len(parts)==6 and parts[3] in ("6","7"),"receipt count")
    require(footer==f"R {slot} {word} {parts[3]} {54 if observed else 34} {hit}","cold observation")
    send(["recorded"])
    require(stream.read(1)==b"","trailing input")
    return dict(steps=record,receipts=int(parts[3]))


def serve(root,address,case,worker=Scorer):
    require(case in ("control","fault"),"case")
    public = json.loads((root/"assignment").read_bytes())
    ids = public["ids"]
    require(len(ids)==8 and all(len(row)==9 for row in ids),"shape")
    transcript = sha256()
    logs = []
    with ExitStack() as stack:
        scorers = {s:worker(root/s,public["pins"][s]) for s in STEPS}
        for peer in scorers.values():
            stack.callback(peer.close)
        server = stack.enter_context(socket.socket(socket.AF_UNIX))
        server.settimeout(190)
        server.bind(address)
        stack.callback(os.unlink,address)
        server.listen(1)
        print("ready",file=sys.stderr,flush=True)
        for slot in range(8):
            conn,_ = server.accept()
            with conn,conn.makefile("rwb") as stream:
                conn.settimeout(110)
                logs.append(session(stream,slot,ids,scorers,case=="fault",transcript))
    result = dict(case=case,mode=public["mode"],logs=logs,transcript=transcript.hexdigest(),
                  assignment=sha256(encoded(ids)).hexdigest(),launches={k:v.launched for k,v in scorers.items()})
    with (root/"receipt").open("xb") as out:
        out.write(encoded(result))


if __name__=="__main__":
    os.umask(0o077)
    serve(Path(sys.argv[1]),*sys.argv[2:])
