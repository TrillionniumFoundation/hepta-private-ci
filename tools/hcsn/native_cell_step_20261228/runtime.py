"""Sealed native ELF loading and durable five-word calls; no coefficient oracle."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
from numeric import SYMBOL


def pin(path):
    data=Path(path).read_bytes()
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def save(path,value):
    with Path(path).open('xb') as f:
        f.write((json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())
        f.flush();os.fsync(f.fileno())


def load(path,digest):
    if platform.system()!='Linux' or platform.machine()!='x86_64':
        raise RuntimeError('Linux x86-64 required')
    data=Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest()!=digest:
        raise ValueError('native image digest differs')
    fd=os.memfd_create('hcsn-cell-step-qualified',os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
    try:
        view=memoryview(data)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError('native image write made no progress')
            view=view[n:]
        fcntl.fcntl(fd,getattr(fcntl,'F_ADD_SEALS',1033),15)
        if fcntl.fcntl(fd,getattr(fcntl,'F_GET_SEALS',1034))&15!=15:
            raise RuntimeError('image seals were not retained')
        library=ctypes.CDLL('/proc/self/fd/'+str(fd))
        function=getattr(library,SYMBOL)
        function.argtypes=[ctypes.c_uint64]*5;function.restype=ctypes.c_uint64
        return fd,library,function
    except BaseException:
        os.close(fd);raise


class Native:
    def __init__(self,path,digest,out):
        self.fd,self.library,self.function=load(path,digest)
        self.journal=(out/'NATIVE_RETURNS.jsonl').open('xb')
        self.attempted=self.observed=self.durable=0

    def retain(self,row):
        self.journal.write((json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode())
        self.journal.flush();os.fsync(self.journal.fileno())

    def call(self,values):
        self.retain(dict(kind='request',sequence=self.attempted,arguments=list(values)))
        self.attempted+=1
        result=self.function(*values)
        self.observed+=1
        self.retain(dict(kind='returned',sequence=self.attempted-1,raw_u64=result))
        self.durable+=1
        return result

    def close(self,status):
        try:self.retain(dict(kind='terminal',status=status,attempted=self.attempted,observed=self.observed,durable=self.durable))
        finally:self.journal.close();os.close(self.fd)
