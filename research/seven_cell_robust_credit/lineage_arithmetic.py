"""Load the two precommitted arithmetic functions with no experiment dependencies."""
import ctypes
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path

from lineage_source import check


def sealed_load(path,item,owned,arities):
    payload=path.read_bytes()
    check(len(payload)==item["elf_bytes"] and sha256(payload).hexdigest()==item["elf"])
    fd=os.memfd_create("lineage-arithmetic",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
    owned.append(fd)
    check(os.write(fd,payload)==len(payload))
    fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
    check(fcntl.fcntl(fd,getattr(fcntl,"F_GET_SEALS",1034))==15)
    check(os.pread(fd,len(payload),0)==payload)
    lib=ctypes.CDLL(f"/proc/self/fd/{fd}",mode=os.RTLD_LOCAL|os.RTLD_NOW)
    check(set(arities)==set(item["symbols"]) and len(arities)==1)
    name=next(iter(arities))
    fn=getattr(lib,name)
    fn.argtypes=[ctypes.c_uint64]*arities[name]
    fn.restype=ctypes.c_uint64
    origin=ctypes.cast(fn,ctypes.c_void_p).value-item["symbols"][name]
    body=ctypes.string_at(origin,item["text_bytes"])
    check(sha256(body).hexdigest()==item["text_sha256"])
    return {name:fn}


def load(folder):
    text=(folder/"manifest.json").read_bytes()
    check(sha256(text).hexdigest()=="5fbf4abab53b7b9bb5d74ab471c35b1a2191c215481a88ebb99204ae71fff743")
    here=Path(__file__).resolve().parent
    check((here/"lineage_native.json").read_bytes()==text)
    handles=[]
    f={}
    for name,item in json.loads(text)["artifacts"].items():
        check(sha256((here/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        f.update(sealed_load(folder/(name+".so"),item,handles,{name:3}))
    return handles,f["linratio"],f["linloss"]
