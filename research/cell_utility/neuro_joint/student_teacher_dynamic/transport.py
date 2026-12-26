"""Pipe framing in a shared local test environment, without networking or provider clients."""
import json
from pathlib import Path
import subprocess
import sys

from prefix import encoded
from stream_owner import require
from .worker import LIMIT


def pack(frame):
    obs = frame.view
    view = [obs.size,obs.past,obs.references,obs.scope] if obs else None
    action = frame.observed
    return [frame.kind,view,frame.calls,[action.indices,action.outside] if action else None,frame.slot]


def write_fixture(path,rows):
    raw = encoded(rows)
    with path.open("xb") as out:
        out.write(raw)
    path.chmod(0o600)
    return len(raw)


class Pipe:
    """One outstanding message per device. The coordinator can fan out across devices."""
    def __init__(self,tally,role,path,*slot):
        require(role in ("device","consumer"),"local fixture")
        args = [sys.executable,"-B","-m",__package__+".worker",role,str(path.absolute()),*map(str,slot)]
        self.child = subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                    cwd=Path(__file__).resolve().parents[2],
                    env=dict(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1"))
        self.tally,self.pending = tally,None

    def send(self,kind,message):
        require(self.pending is None and self.child.poll() is None,"one outstanding frame")
        raw = encoded(message)+b"\n"
        require(len(raw)<=LIMIT,"wire length")
        self.pending = kind
        self.child.stdin.write(raw)
        self.child.stdin.flush()
        self.tally[kind]["requests"] += 1
        self.tally[kind]["sent"] += len(raw)

    def receive(self):
        require(self.pending is not None,"pending")
        raw = self.child.stdout.readline(LIMIT+1)
        require(0<len(raw)<=LIMIT and raw.endswith(b"\n"),"framed reply")
        data = json.loads(raw)
        require(encoded(data)+b"\n"==raw,"canonical reply")
        self.tally[self.pending]["received"] += len(raw)
        self.pending = None
        return data

    def exchange(self,kind,message):
        self.send(kind,message)
        return self.receive()

    def close(self):
        if self.child.stdin.closed:
            return
        try:
            if self.pending is None and self.child.poll() is None:
                self.send("process",["exit"])
            elif self.child.poll() is None:
                self.child.terminate()
            code = self.child.wait(timeout=15)
            require(code==0,"worker failed")
        finally:
            if self.child.poll() is None:
                self.child.kill()
                self.child.wait()
            self.child.stdout.close()
            self.child.stdin.close()
