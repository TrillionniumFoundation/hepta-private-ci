"""Minimal signed-test adapter. Only Python stdlib and the two pinned HIA images."""
from collections import Counter
import ctypes
import fcntl
import json
import os

from sense_prepare import BIAS,HERE,check,digest,pin

OLD="cb1257075a49556d21fea3c8678946be12ca3c1ff60e3bb3e5c14f644cb4831f"
NEW="2c8bef8d3967e39392e6672de4931c8fc2bd3093bec874dc3810fdaecc2f4089"
FIT="4a6cd74f6946dc4664dfc6160e55626959214b879aaa51737f9166906f532119"


def book():
    raw=(HERE/"quarter_lock.json").read_bytes()
    check(pin(raw)==FIT,"fit")
    return json.loads(raw)


def mapped(folder,key,name,owned):
    raw=(folder/"manifest.json").read_bytes()
    check(pin(raw)==key and raw==(HERE/(name+"_kernel.json")).read_bytes(),"image identity")
    record=json.loads(raw)
    item=record["artifacts"][name+"_cells"]
    check(digest(HERE/item["source"])==item["source_sha256"],"source")
    image=(folder/(name+"_cells.so")).read_bytes()
    check(pin(image)==item["elf"] and len(image)==item["elf_bytes"],"library")
    fd=os.memfd_create("quarter",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
    owned.append(fd)
    check(os.write(fd,image)==len(image),"load")
    fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
    check(fcntl.fcntl(fd,getattr(fcntl,"F_GET_SEALS",1034))==15,"immutable")
    check(os.pread(fd,len(image),0)==image,"readback")
    handle=ctypes.CDLL(f"/proc/self/fd/{fd}",mode=os.RTLD_LOCAL|os.RTLD_NOW)
    starts=set()
    symbols={}
    for label,offset in item["symbols"].items():
        fn=getattr(handle,label)
        fn.argtypes=[ctypes.c_uint64]*record["arguments_u64"][label]
        fn.restype=ctypes.c_uint64
        starts.add(ctypes.cast(fn,ctypes.c_void_p).value-offset)
        symbols[label]=fn
    check(len(starts)==1 and pin(ctypes.string_at(starts.pop(),item["text_bytes"]))==item["text_sha256"],"code")
    return symbols


class Machine:
    def __init__(self,old,new):
        self.fds=[]
        self.calls=Counter()
        try:
            self.f=mapped(old,OLD,"sense",self.fds)
            self.f.update(mapped(new,NEW,"quarter",self.fds))
        except Exception:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def call(self,name,*args):
        self.calls[name]+=1
        label=("sense_" if name=="action" else "quarter_")+name
        value=self.f[label](*args)
        check(value!=2**64-1,"HIA numeric domain")
        return value

    def action(self,prior,parcel):
        raw=int.from_bytes(parcel,"little",signed=True)+BIAS if parcel else 0
        return self.call("action",prior+BIAS,raw,int(parcel is not None))-BIAS

    def receipt(self,old,actual,r,n):
        net=self.call("receipt",old,actual,r,n)-1088
        check(net==old-actual-8*n,"HIA billed value")
        return net


def pattern(api,row,method,active):
    check(method=="combined" and row[8] in (0,1) and row[6] in (0,1,2),"combined paths")
    if not row[8]:
        return bytes([row[6]]*4)
    j,t=active["inherited"]
    k=(0,1,2,4,8,16,32,64,65)[j]
    sig=[]
    for phase in (4,1,2,3):
        cut=api.call("cut",row[0],row[phase],k)
        order=api.call("buy",cut,t+1089)
        check(order in (0,1),"buy")
        sig.append(3*order)
    return bytes(sig)


def input_value(history,route):
    return (history[-1],history[-3],history[-1]+2*(history[-1]-history[-2]),history[-1])[route]


def loss(e,scale):
    return min(1024,e*e*scale[0]//scale[1])
