"""Small stdlib-only consumer for one pinned directory and three distinct f0 entry points."""
from collections import Counter
import ctypes as ct
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from pair_peer import image
from sense_prepare import HERE,check,digest,dump,pin,put
from signed_learn import Learner

PARENT="ab2e75dddbf67d4f4f064fe6d5546473b9fdc2ad4a491622bb58d14eebfc9a16"
FOREST="ec7128960d4e001de4b0dafe8d3d3a788a7ea10ccb2c5070a3aebfc9540a9b99"


def declarations():
    orig=(HERE/"uniform_lock.json").read_bytes()
    extra=(HERE/"forest_kernel.json").read_bytes()
    check(pin(orig)==PARENT and pin(extra)==FOREST,"assembly receipts")
    spec=json.loads(orig)
    prediction=json.loads(extra)
    check(all(prediction[k]==spec["scalar"][k] for k in ("compiler","tree","files")),"single compiler")
    spec["inputs"]["forest_kernel.json"]=FOREST
    spec["buffers"].append(prediction)
    return spec


def metadata(spec):
    sources=dict(spec["scalar"]["artifacts"])
    for item in spec["buffers"]:
        sources[item["library"]]=item["entry"]
    check(len(sources)==len({item["elf"] for item in sources.values()})==32,"independent libraries")
    return sources


def install(base,new,folder):
    check(not folder.exists() and not folder.is_symlink(),"new destination")
    check(digest(base/"manifest.json")==PARENT,"base distribution")
    spec=declarations()
    sources=metadata(spec)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        staging=Path(tmp)/"sealed"
        staging.mkdir(mode=0o700)
        for name,item in sources.items():
            source=(new if name=="forest" else base)/(name+".so")
            check(source.is_file() and not source.is_symlink(),"file type")
            code=source.read_bytes()
            check(pin(code)==item["elf"],"source module")
            put(staging/source.name,code)
        put(staging/"manifest.json",dump(spec))
        api=Stack(staging)
        try:
            result=api.inventory
        finally:
            api.close()
        staging.rename(folder)
    return result


class Stack(Learner):
    def __init__(self,folder):
        self.fds=[]
        self.f={}
        self.buffers={}
        self.calls=Counter()
        spec=declarations()
        entries=metadata(spec)
        expected={name+".so" for name in entries}|{"manifest.json"}
        check(folder.is_dir() and not folder.is_symlink() and {k.name for k in folder.iterdir()}==expected,
              "package members")
        check(all(k.is_file() and not k.is_symlink() for k in folder.iterdir()),"regular files")
        raw=(folder/"manifest.json").read_bytes()
        check(raw==dump(spec),"pinned image family")
        self.lock=pin(raw)
        try:
            arity=spec["scalar"]["arguments_u64"]
            for name,item in entries.items():
                symbols=item["symbols"]
                primary=next(iter(symbols))
                fn=image(folder/(name+".so"),item,primary,self.fds)
                if name not in spec["scalar"]["artifacts"]:
                    check(list(symbols)==["f0"],"borrowed export")
                    fn.argtypes=[ct.c_void_p,ct.c_uint64]*3
                    self.buffers[name]=fn
                    continue
                origin=ct.cast(fn,ct.c_void_p).value-symbols[primary]
                lib=ct.CDLL(f"/proc/self/fd/{self.fds[-1]}",mode=os.RTLD_LOCAL|os.RTLD_NOW)
                for label,distance in symbols.items():
                    entry=getattr(lib,label)
                    check(label not in self.f and ct.cast(entry,ct.c_void_p).value==origin+distance,"scalar address")
                    entry.argtypes=[ct.c_uint64]*arity[label]
                    entry.restype=ct.c_uint64
                    self.f[label]=entry
            check(len(set(self.fds))==32 and len(self.f)==52 and set(self.f)==set(arity),"all scalar identities")
            check(len({ct.cast(v,ct.c_void_p).value for v in self.buffers.values()})==3,"qualified functions")
            self.inventory=dict(lock=self.lock,modules=len(self.fds),scalars=len(self.f),qualified=sorted(self.buffers),
                              text=sum(i["text_bytes"] for i in entries.values()),
                              total=sum(i["elf_bytes"] for i in entries.values()),bootstrap=self.probe())
        except Exception:
            self.close()
            raise

    def probe(self):
        # Cold compatibility checks use no training examples or outcomes.
        receipt=bytearray()
        def require(key,src,workspace,expected):
            pure=[src,b"\xd3"*len(expected),workspace]
            guard=b"\x7d"*16
            ins=[ct.create_string_buffer(guard+x+guard,len(x)+32) for x in pure]
            args=[v for buf,part in zip(ins,pure,strict=True) for v in (ct.addressof(buf)+16,len(part))]
            check(self.buffers[key](*args)==len(expected),"borrowed size")
            pure[1]=expected
            check(all(buf.raw==guard+x+guard for buf,x in zip(ins,pure,strict=True)),"borrowed response "+key)
            receipt.extend(key.encode()+expected)
        frame=struct.Struct("<8Qi").pack
        start=frame(1,1,7,1,0,0,0,0,0)
        written=frame(1,1,7,1,1,1,1,0,-19)
        require("register_live",start,frame(1,1,7,1,0,1,1,0,-19),bytes(16)+written+bytes(4))
        clock=struct.pack("<5Q",1,6,11,11,0)
        require("temporal_credit",clock.ljust(128,b"\0"),b"",clock+struct.pack("<3Q",1,0,0))
        # A zero sum after one hundred negative one-unit leaves and a positive bias.
        leaf=struct.pack("<QQ",(1<<63)+131071,(1<<48)-1)
        for i in (99,100,101):
            expected=struct.pack("<QQQ",*divmod(202*(1<<64)+i-100,1<<48),int(i>100))
            require("forest",struct.pack("<QQ",131072,i)+leaf*2900,bytes(120),expected)
        after=frame(1,1,7,1,2,2,1,0,-19)
        require("register_live",written,frame(1,3,7,1,1,2,1,0,0),
                struct.pack("<QQ",1,1)+after+struct.pack("<i",-19))
        return pin(receipt)


if __name__=="__main__":
    print(json.dumps(install(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
