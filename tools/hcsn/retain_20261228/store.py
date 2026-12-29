"""One local, cooperating process group. No authentication or external authority."""
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import struct

import numpy as np
from .field import COUNT,SOURCES,EMPTY,NUM,key,merge,require,small

NONE = 255
HEADER = struct.Struct('<8s32sQ'+'QBBB'*SOURCES)
OVERHEAD = HEADER.size+32


def record(kind,parent,gen,owners,body):
    head = HEADER.pack(kind,bytes.fromhex(parent),gen,*(x for row in owners for x in row))
    data = head+body
    return data+sha256(data).digest()


def check(payload,engine,parent):
    require(len(payload)==OVERHEAD+engine.width,'snapshot size')
    raw = memoryview(payload)
    require(sha256(raw[:-32]).digest()==raw[-32:],'snapshot checksum')
    kind,p,gen,*r = HEADER.unpack_from(raw)
    require(kind==engine.kind and p.hex()==parent,'field or parent')
    owners = [tuple(r[i:i+4]) for i in range(0,len(r),4)]
    require(sum(o[0] for o in owners)==gen,'generation')
    for rev,k,b,a in owners:
        require((k==NONE and b==a==EMPTY) or
                (rev and k<COUNT and b<=EMPTY and a<=EMPTY and b!=a),'undo metadata')
    return gen,owners,payload[HEADER.size:-32]


class Store:
    def __init__(self,root,engine,model):
        self.root = Path(root)
        self.engine,self.parent,self.lexicon = engine,model.parent,model.lexicon
        self.current = self.root/'current.bin'
        self.stage = self.root/'stage.bin'
        self.recoveries = 0

    @contextmanager
    def locked(self):
        with (self.root/'lock').open('a+b') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f,fcntl.LOCK_UN)

    def initialize(self):
        self.root.mkdir(mode=0o700)
        with self.locked():
            self.publish(0,[(0,NONE,EMPTY,EMPTY)]*SOURCES,self.engine.initial(),None)

    def load(self):
        data = check(self.current.read_bytes(),self.engine,self.parent)
        if self.stage.exists():
            self.stage.unlink()
            self.recoveries += 1
        return data

    def snapshot(self):
        with self.locked():
            return self.load()

    def publish(self,gen,owners,body,hook):
        payload = record(self.engine.kind,self.parent,gen,owners,body)
        with self.stage.open('xb') as f:
            f.write(payload[:len(payload)//2])
            if hook:
                f.flush()
                hook('partial')
            f.write(payload[len(payload)//2:])
            f.flush()
            os.fsync(f.fileno())
        require(self.stage.read_bytes()==payload,'stage readback')
        if hook:
            hook('staged')
        os.replace(self.stage,self.current)
        if hook:
            hook('replaced')
        fd = os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        if hook:
            hook('durable')
        require(self.current.read_bytes()==payload,'published readback')

    def lookup(self,code,owner=None):
        k = key(code,self.lexicon)
        gen,owners,body = self.snapshot()
        if owner is not None:
            index = small(owner,SOURCES)*COUNT+k
            value = int(self.engine.read(body,np.array([index]))[0])
            return gen,owners[owner][0],value
        group = self.engine.read(body,k+np.arange(SOURCES)*COUNT)
        return gen,merge(group)

    def apply(self,actor,owner,expected,code,op,value=None,hook=None):
        # actor is the simulated host's scope, never a model-generated permission.
        require(small(actor,SOURCES)==small(owner,SOURCES),'scope')
        small(expected,1<<64)
        k = key(code,self.lexicon)
        require(type(op) is str and op in ('put','delete','undo'),'operation')
        if op=='put':
            small(value,EMPTY)
        else:
            require(value is None,'unexpected payload')
        with self.locked():
            gen,owners,body = self.load()
            rev,last,before,after = owners[owner]
            require(expected==rev and gen<2**64-1,'stale revision or generation overflow')
            position = owner*COUNT+k
            slot = np.array([position])
            old = int(self.engine.read(body,slot)[0])
            if op=='undo':
                require(last==k and old==after,'no matching undo')
                new = before
                owners[owner] = (rev+1,NONE,EMPTY,EMPTY)
            else:
                new = EMPTY if op=='delete' else value
                require(new!=old,'unchanged')
                owners[owner] = (rev+1,k,old,new)
            fresh = self.engine.update(body,position,old,new)
            require(int(self.engine.read(fresh,slot)[0])==new,'failed target')
            self.publish(gen+1,owners,fresh,hook)
            return gen+1,rev+1,old,new
