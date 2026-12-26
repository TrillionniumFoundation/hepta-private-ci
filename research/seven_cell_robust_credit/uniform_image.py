"""One research package for the seven roles. Module-qualified borrowed symbols and sealed scalar images."""
from collections import Counter
import ctypes as ct
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from artifact_set import build_pinned,sealed_load
import candidate_image as legacy
from pair_peer import image
from replay import HERE,digest,read,same
import temporal_image

OLD="57c57185b3f57bd2cdd6ce5edbd71772c4aa33eaf0257f052b721b729131823e"
ADDITIONS=("lag","offspring","outside","sense","fine","quarter","month","signed","dialogue")
CREDIT="19b14709e15d38e814c6ec533ec4d33f0d0dac8b917a93c55a52a22d983ca3ec"
FILE="uniform_lock.json"


def manifests():
    original=legacy.fixed()
    same(legacy.packed(original),(HERE/legacy.LOCK).read_bytes(),"base descriptor")
    same(digest(HERE/legacy.LOCK),OLD,"original 21 images")
    scalar=original["scalar"]
    inputs={legacy.LOCK:OLD}
    for name in ADDITIONS:
        item=name+"_kernel.json"
        inputs[item]=digest(HERE/item)
        spec=read(item)
        for k,v in scalar.items():
            if k not in ("arguments_u64","artifacts"):
                same(spec[k],v,"same compiler and ABI "+k)
        for k in ("arguments_u64","artifacts"):
            same(set(scalar[k])&set(spec[k]),set(),"unique name "+k)
            scalar[k].update(spec[k])
    same(len(scalar["artifacts"]),29,"scalar count")
    inputs["temporal_kernel.json"]=digest(HERE/"temporal_kernel.json")
    same(inputs["temporal_kernel.json"],CREDIT,"temporal contract")
    credit=read("temporal_kernel.json")
    for k in ("compiler","tree","files"):
        same(credit[k],scalar[k],"Q24 compiler")
    same([digest(temporal_image.CODE),digest(temporal_image.RULES)],[credit["source"],credit["contract"]],"Q24 source")
    interfaces=[original["buffer"],credit]
    same([s["library"] for s in interfaces],["register_live","temporal_credit"],"qualified f0")
    for k,v in scalar["artifacts"].items():
        same(digest(HERE/v["source"]),v["source_sha256"],"pinned source "+k)
    return dict(scalar=scalar,buffers=interfaces,inputs=inputs,production=False,authority=False,installation=False)


def lock():
    data=manifests()
    same(legacy.packed(data),(HERE/FILE).read_bytes(),"pinned uniform manifest")
    return data


def elements(data):
    return {**data["scalar"]["artifacts"],**{i["library"]:i["entry"] for i in data["buffers"]}}


def check(folder,data):
    entries=elements(data)
    same(len(entries),31,"all libraries")
    same(len(set(v["elf"] for v in entries.values())),31,"distinct digests")
    expected={name+".so" for name in entries}|{"manifest.json"}
    same({x.name for x in folder.iterdir()},expected,"exact file set")
    same(all(x.is_file() and not x.is_symlink() for x in folder.iterdir()),True,"regular files")
    same((folder/"manifest.json").read_bytes(),legacy.packed(data),"package identity")
    for name,spec in entries.items():
        path=folder/(name+".so")
        same([path.stat().st_size,digest(path)],[spec["elf_bytes"],spec["elf"]],"checked "+name)
    return dict(images=len(entries),exports=sum(len(v["symbols"]) for v in entries.values()),
                text_bytes=sum(v["text_bytes"] for v in entries.values()),size=sum(v["elf_bytes"] for v in entries.values()),
                lock=digest(folder/"manifest.json"))


def build(compiler,repo,dest,*reuse):
    data=lock()
    if dest.exists() or dest.is_symlink():
        raise FileExistsError("new package required")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work=Path(tmp)
        if reuse:
            (base,)=reuse
        else:
            base=work/"base"
            legacy.build(compiler,repo,base)
        same(legacy.inventory(base,legacy.fixed())["lock"],OLD,"base manifest")
        table=data["scalar"]["artifacts"]
        names={k:k for k in table if k not in legacy.SCALARS}
        same(len(names),9,"extra scalar count")
        arity={k:v for k,v in data["scalar"]["arguments_u64"].items() if k not in legacy.ARITIES}
        built=build_pinned(compiler,work/"extras",names,arity,{k:table[k]["elf"] for k in names})
        same(built["artifacts"],{k:table[k] for k in names},"same added images")
        clock=temporal_image.build(compiler,work/"clock")
        same(clock,data["buffers"][1],"clock memory contract")
        out=work/"ready"
        out.mkdir(mode=0o700)
        for name in elements(data):
            location=work/"clock" if name=="temporal_credit" else work/"extras" if name in names else base
            src=location/(name+".so")
            shutil.copyfile(src,out/src.name)
        (out/"manifest.json").write_bytes(legacy.packed(data))
        result=check(out,data)
        out.rename(dest)
    return result


class Distribution:
    def __init__(self,folder):
        data=lock()
        self.info=check(folder,data)
        self.ops={}
        self.owned=[]
        self.calls=Counter()
        try:
            arity=data["scalar"]["arguments_u64"]
            for name,entry in data["scalar"]["artifacts"].items():
                self.ops.update(sealed_load(folder/(name+".so"),entry,self.owned,arity))
            same(set(self.ops),set(arity),"all scalar exports")
            self.borrowed={}
            for descriptor in data["buffers"]:
                library=descriptor["library"]
                entry=descriptor["entry"]
                fn=image(folder/(library+".so"),entry,"f0",self.owned)
                fn.argtypes=[ct.c_void_p,ct.c_uint64]*3
                if library=="temporal_credit":
                    fn.restype=ct.c_uint32
                self.borrowed[library]=fn
            self.memory=self.borrowed["register_live"]
            self.clock=self.borrowed["temporal_credit"]
            same(len({ct.cast(f,ct.c_void_p).value for f in self.borrowed.values()}),2,"distinct f0 pointers")
            same(len(set(self.owned)),31,"individual sealed handles")
        except Exception:
            self.close()
            raise

    def close(self):
        while self.owned:
            os.close(self.owned.pop())


if __name__=="__main__":
    if sys.argv[1:]==["manifest"]:
        sys.stdout.buffer.write(legacy.packed(manifests()))
    else:
        print(json.dumps(build(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True,indent=2))
