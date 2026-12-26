"""Interleaved shadow trials. No effect handles, text inputs, host IDs or persistent state."""
from dataclasses import dataclass,field
from enum import IntEnum
from hashlib import sha256
from struct import Struct

import numpy as np

from compact import D, q24, solve
from prefix import require

MAX_TASKS = 1024
MAX_OPEN = 64
MAX_STEPS = 1024
MAX_ROWS = 65535
HELLO = Struct("<4sB32s")
REQUEST = Struct("<BIHH")
ANSWER = Struct("<BIB32s")
NO_CHOICE = 255


class Op(IntEnum):
    OPEN = 1
    PREFIX = 2
    UNRESOLVED = 3
    LEARN = 4
    FAILED = 5
    NOT_GRANTED = 6
    CENSORED = 7
    CANCEL = 8
    WITHDRAW = 9
    INSPECT = 10
    EXIT = 11


@dataclass(frozen=True)
class Snapshot:
    generation: int
    head: np.ndarray
    digest: bytes


@dataclass
class Attempt:
    base: Snapshot
    rows: list = field(default_factory=list)
    sealed: bool = False


def freeze(counts,generation):
    w = q24(solve(counts))
    w.flags.writeable = False
    return Snapshot(generation,w,sha256(w.tobytes()).digest())


def validate(z,m):
    require(z.shape==(D+m,D) and z.dtype.kind in "iu" and z.min()>=0, "matrix")
    n = int(z[D-1,D-1])
    require(0<n<=MAX_ROWS and z.max()<=n and np.array_equal(z[:D],z[:D].T),"mass")
    require(np.array_equal(z[D:].sum(axis=0),z[D-1]) and
            np.array_equal(z[:D].diagonal(),z[D-1]), "marginals")


def answer(op,model,prediction=NO_CHOICE):
    return ANSWER.pack(op,model.generation,prediction,model.digest)


class Learner:
    def __init__(self,prior,backend):
        self.m = len(prior)-D
        require(1<=self.m<=16, "actions")
        validate(prior,self.m)
        self.total = prior.astype(np.int64)
        self.live = freeze(self.total,0)
        self.backend = backend
        self.opened = {}
        self.accepted = {}
        self.used = set()

    def apply(self,op,key,index,body):
        require(type(body) is bytes and isinstance(op,Op),"type")
        if op in (Op.INSPECT,Op.EXIT):
            require((key,index,body)==(0,0,b""),"empty")
            require(op!=Op.EXIT or not self.opened,"unfinished")
            return answer(op,self.live)
        require(1<=key<=2**32-1, "local key")
        if op==Op.OPEN:
            require(key not in self.used and len(self.used)<MAX_TASKS and
                    len(self.opened)<MAX_OPEN and index==0 and not body,"open")
            self.opened[key] = Attempt(self.live)
            self.used.add(key)
            return answer(op,self.live)
        if op==Op.WITHDRAW:
            require(key in self.accepted and index==0 and not body,"withdraw")
            new = self.total-self.accepted[key]
            validate(new,self.m)
            model = freeze(new,self.live.generation+1)
            self.total,self.live = new,model
            del self.accepted[key]
            # Earlier views cannot be used to complete an in-flight update.
            self.opened.clear()
            return answer(op,self.live)
        require(key in self.opened,"inactive")
        item = self.opened[key]
        require(index==len(item.rows),"order")
        if op==Op.PREFIX:
            require(not item.sealed and index<MAX_STEPS and len(body)==8,"features")
            x = np.ones(D,dtype=np.uint8)
            x[:64] = np.unpackbits(np.frombuffer(body,dtype=np.uint8),bitorder="little")
            predicted = self.backend.infer(item.base.head,x)
            require(type(predicted) is int and 0<=predicted<self.m, "action")
            item.rows.append(x)
            return answer(op,item.base,predicted)
        if op==Op.UNRESOLVED:
            require(not item.sealed and not body and index>0, "pending")
            item.sealed = True
            return answer(op,self.live)
        if op==Op.LEARN:
            require(len(body)==index and index>0 and max(body)<self.m, "labels")
            require(self.total[D-1,D-1]+index<=MAX_ROWS, "budget")
            x = np.stack(item.rows)
            y = np.frombuffer(body,dtype=np.uint8)
            increment = self.backend.count(x,y,self.m)
            validate(increment,self.m)
            require(increment[D-1,D-1]==index,"observed rows")
            new = self.total+increment.astype(np.int64)
            validate(new,self.m)
            model = freeze(new,self.live.generation+1)
            self.accepted[key] = increment.astype("<u2")
            self.total,self.live = new,model
        else:
            require(op in (Op.CANCEL,Op.CENSORED,Op.NOT_GRANTED,Op.FAILED) and not body,"status")
        del self.opened[key]
        return answer(op,self.live)


def serve(learner,source,sink):
    while True:
        frame = source.read(REQUEST.size)
        require(len(frame)==REQUEST.size,"truncated header")
        code,key,index,length = REQUEST.unpack(frame)
        require(length<=MAX_STEPS,"payload")
        body = source.read(length)
        require(len(body)==length,"short payload")
        op = Op(code)
        sink.write(learner.apply(op,key,index,body))
        sink.flush()
        if op==Op.EXIT:
            break
