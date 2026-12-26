"""Per-node shadow adapter. The barrier flag is provided by the caller, not inferred locally."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
import json
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
import zlib

from . import train as t

HERE,d,g,np,check=t.HERE,t.d,t.g,t.a.np,t.check
word=ct.c_uint64
integer=ct.c_int
ptr=ct.c_void_p
data=ct.c_char_p


@contextmanager
def compiled():
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared"]
    compiler=Path(which("g++"))
    with TemporaryDirectory() as folder:
        target=Path(folder)/"device.so"
        subprocess.run([compiler,*flags,"device.cc","-o",target],check=True,cwd=HERE)
        meta=t.metadata(target.read_bytes())
        meta.update(compiler=t.sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip(),flags=flags)
        dll=ct.CDLL(str(target))
        dll.validate.argtypes=[data,integer,integer]
        dll.start.argtypes=[ptr,word,data,integer]
        dll.start.restype=None
        dll.request.argtypes=[ptr,word,integer]
        dll.receive.argtypes=[ptr,word,integer,data,integer,integer,integer]
        vector=lambda dtype:np.ctypeslib.ndpointer(dtype,flags="C_CONTIGUOUS")
        u8=vector(np.uint8)
        dll.run.argtypes=[data,integer,integer,vector(np.uint16),u8,u8,integer,integer,u8,u8]
        yield dll,meta


class Adapter:
    def __init__(self,dll,packet):
        record=json.loads((HERE/"selection.json").read_bytes())
        check(type(packet) is bytes and record["files"]==t.identity() and t.metadata(packet)==record["packet"])
        self.k=record["trials"][str(record["selected"])]["radius"]
        check(dll.validate(packet,len(packet),self.k)==0)
        self.dll,self.packet=dll,packet

    def run(self,peers,tags,complete):
        check(peers.ndim==2 and tags.shape==complete.shape==peers.shape)
        n,z=peers.shape
        check(n%g.N==0 and 1<=n//g.N<1<<31 and 1<=z<=48)
        demands=np.empty(peers.shape,dtype=np.uint8)
        actions=np.empty_like(demands)
        check(self.dll.run(self.packet,len(self.packet),self.k,peers,tags,complete,n//g.N,z,demands,actions)==0)
        return demands,actions


class Node:
    """A missing or stale frame disables all remaining exchange until a new shared epoch."""
    def __init__(self,adapter):
        self.a=adapter
        self.epoch=-1
        self.state=(word*2)()

    def reset(self,epoch):
        check(type(epoch) is int and self.epoch<epoch<1<<64)
        self.epoch=epoch
        self.a.dll.start(self.state,epoch,self.a.packet,self.a.k)

    @staticmethod
    def valid(epoch,slot):
        return type(epoch) is int and 0<=epoch<1<<64 and type(slot) is int and 0<=slot<g.N

    def request(self,epoch,slot):
        if not self.valid(epoch,slot):
            return self.a.dll.request(self.state,0,-1)
        return self.a.dll.request(self.state,epoch,slot)

    def receive(self,epoch,slot,peer=None,tag=None,complete=False):
        if not self.valid(epoch,slot):
            return self.a.dll.receive(self.state,0,-1,self.a.packet,0,0,0)
        current=(complete is True and type(peer) is int and 0<=peer<19600 and type(tag) is int and 0<=tag<4)
        return self.a.dll.receive(self.state,epoch,slot,self.a.packet,peer if current else 0,
                                  tag if current else 0,int(current))
