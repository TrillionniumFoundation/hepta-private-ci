"""Viewer transport, loss/restart controls and exact publication accounting."""
from collections import Counter
from contextlib import closing
from pathlib import Path
import subprocess
import sys

from prefix import encoded,root
from stream_owner import require
from ..student_teacher_dynamic.transport import Pipe
from ..student_teacher_dynamic.control import wire
from . import codec


class Local(Pipe):
    def __init__(self,tally,path):
        args = [sys.executable,"-B","-m",__package__+".viewer",str(path.absolute())]
        self.child = subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                    cwd=Path(__file__).resolve().parents[2],
                    env=dict(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1"))
        self.tally,self.pending = tally,None

    def terminate(self):
        require(self.pending is None and self.child.poll() is None,"local crash fixture")
        self.child.kill()
        status = self.child.wait(timeout=15)
        self.child.stdout.close()
        self.child.stdin.close()
        require(status!=0,"forced exit")


class Feed:
    def __init__(self,stack,tally,path):
        self.stack,self.tally,self.path = stack,tally,path
        self.client = self.previous = None
        self.epoch = 0
        self.costs = Counter()
        self.choices = Counter()

    def boot(self):
        self.client = self.stack.enter_context(closing(Local(self.tally,self.path)))
        require(self.client.exchange("control",["approve",True])==["approved"],"read-only")
        require(self.client.exchange("control",["anchor",self.epoch])==["paused",self.epoch],"target")

    def suspended(self):
        require(self.client.exchange("checks",["predict",self.epoch])==["denied"],"uncommitted")

    def pause(self,op):
        self.epoch += 1
        if self.client is None:
            self.boot()
        else:
            require(self.client.exchange("control",["pause",self.epoch,op])==
                    ["paused",self.epoch],"retire prior publication")
        if op=="withdraw":
            self.previous = None
        require(self.client.exchange("checks",["predict",self.epoch-1])==["denied"],"stale request")
        self.suspended()

    def restart(self):
        self.client.terminate()
        self.previous = None
        self.boot()
        self.suspended()
        require(self.client.exchange("checks",["anchor",self.epoch-1])==["denied"],"old anchor")

    def offer(self,value,*,drop=False,lose_receipt=False):
        epoch = self.epoch
        options = codec.candidates(epoch,value,self.previous)
        sizes = {k:wire(msg) for k,msg in options.items()}
        self.costs.update(sizes)
        if self.previous is not None:
            self.costs["eligible"] += 1
            self.costs["eligible_full"] += min(sizes[k] for k in codec.FULL)
        selected = codec.shortest(options)
        if drop:
            self.suspended()
            selected = codec.shortest({k:options[k] for k in codec.FULL})
        msg = options[selected]
        self.choices[selected] += 1
        self.costs["sent"] += wire(msg)
        if lose_receipt:
            self.client.exchange("retry",msg)
            self.suspended()
        response = self.client.exchange("publication",msg)
        require(response==["staged",epoch,root(value)],"candidate mismatch")
        self.suspended()
        require(self.client.exchange("commit",["commit",epoch,root(value)])==
                ["active",epoch],"activation")
        check_base = self.previous
        self.previous = value
        return selected,sizes,options,check_base

    def close(self):
        require(self.client.exchange("control",["revoke"])==["closed"],"local withdrawal")
        self.suspended()
        self.previous = None
        self.client.close()


def compare(options,previous,exact):
    for entry in options.values():
        recovered = codec.decode(*entry[1:],previous)
        require(encoded(recovered)==encoded(exact),"lossy model encoding")
