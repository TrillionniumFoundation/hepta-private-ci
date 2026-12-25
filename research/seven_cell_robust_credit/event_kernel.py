"""Event-gated first/latest registers and two-dimensional Q24 traces."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import artifact_set
from pair_peer import H, Kernels, check, image
from replay import HERE, read, same

Q = 1 << 24
ELF = "1a848a5fc8d501641e19793de6ca3b0036bf4d9358326cf3f93463e9eb6efcaa"
LOCK = "event_kernel.json"


def build(compiler,folder):
    return artifact_set.build_pinned(compiler,folder,{"event_write":"event_write"},
                                    {"event_write":3},{"event_write":ELF})


class Native(Kernels):
    def __init__(self,reg,time,folder):
        super().__init__(reg,time)
        same((folder/"manifest.json").read_bytes(),(HERE/LOCK).read_bytes(),"event lock")
        spec = read(LOCK)["artifacts"]["event_write"]
        same(spec["elf"],ELF,"previous image")
        self.gate = image(folder/"event_write.so",spec,"event_write",self.fds)
        self.gate.argtypes = [ct.c_uint64]*3
        self.text += spec["text_bytes"]
        self.count = [0,0,0]

    def trace(self,last,drive,tau):
        out = self.temporal(last+H,drive+H,tau,1)-H
        self.count[0] += 1
        numerator = tau*last+drive
        same(out,(-1 if numerator<0 else 1)*(abs(numerator)//(tau+1)), "temporal")
        return out

    def event(self,now,last,radius):
        chosen = self.gate(now+H,last+H,radius)
        self.count[1] += 1
        same(chosen,int(abs(now-last)>radius),"write")
        return bool(chosen)


FRAME = struct.Struct("<8Qi")


class Pair:
    """Run the macro using actual f0 results. Compare to an independent state step."""
    def __init__(self,api):
        self.api = api
        self.state = [FRAME.pack(1,1,g,1,0,0,0,0,0) for g in (7,9)]
        self.first = self.latest = None
        self.history = sha256()

    def call(self,slot,operation,value=0):
        raw = self.state[slot]
        schema,width,g,epoch,rev,seq,occupied,reserved,item = FRAME.unpack(raw)
        same([schema,width,reserved,seq],[1,1,0,rev],"identity")
        target = epoch+int(operation==4)
        cmd = FRAME.pack(1,operation,g,epoch,rev,seq+1,target,0,value)
        output = self.api.transition(raw,cmd)
        self.api.count[2] += 1
        self.history.update(raw+cmd+output)
        flag,memory_epoch = (occupied,epoch) if operation==3 else (0,0)
        readout = item if operation==3 else 0
        if operation==1:
            same(occupied,0,"write once")
            occupied,item = 1,value
        elif operation==4:
            occupied,item = 0,0
        expected = struct.pack("<IQQ",88,flag,memory_epoch)
        expected += FRAME.pack(1,1,g,target,rev+1,seq+1,occupied,0,item)
        expected += struct.pack("<i",readout)
        same(output,expected,"native post-state and read")
        self.state[slot] = output[20:88]
        return struct.unpack("<i",output[88:])[0]

    def advance(self,write,value):
        if write:
            if self.first is None:
                self.call(0,1,value)
                self.first = value
            self.call(1,4)
            self.call(1,1,value)
            self.latest = value
        same(self.call(0,3),self.first,"preserved first")
        latest = self.call(1,3)
        same(latest,self.latest,"latest")
        return latest


def stream(api,x,mode,option,tau):
    pair = Pair(api)
    history = []
    z = w = 0
    for t,v in enumerate(x):
        count = sum(api.count)
        if t==0 or mode=="every":
            write = True
        elif mode=="event":
            write = api.event(v,pair.latest,option)
        elif mode=="periodic":
            write = t%option==0
        else:
            raise ValueError("gate")
        m = pair.advance(write,v)
        z,w = (api.trace(z,m,tau),api.trace(w,z,tau)) if t else (m,0)
        calls = sum(api.count)-count
        expected = 5 if not t else 4+2*int(write)+int(mode=="event")
        same(calls,expected,"cost")
        history.append((m,z,w,int(write),calls))
    return history,pair.history.hexdigest()


if __name__ == "__main__":
    print(build(*(Path(x).resolve() for x in sys.argv[1:]))["artifacts"]["event_write"])
