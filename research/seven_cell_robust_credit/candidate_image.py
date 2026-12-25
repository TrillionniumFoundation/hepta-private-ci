"""Build and pin a single research distribution for both numerical ABIs."""
import contextlib
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import artifact_set
import event_kernel
import fused_step
import mem_image
import register_edit
import schedule_set
from pair_peer import image
from replay import HERE,read,digest,same

LOCK="candidate_lock.json"
PINS={
    "schedule_lock.json":"08e5bbd5617c650101f23c72e6500dba10f3ac985077acceb446945b7b134434",
    "event_kernel.json":"2272831ff31944ea588840a5e0d98630bf9db463a96c4e30aea022b72df7147a",
    "event_fused.json":"c820c148c3e193d5a567e41d72807dee984589d256769d158c714bd89b7a4fa2",
    "register_variants.json":"1c4232874fe5fb308cde6420247a63e32b8e5eadad2967fdc50998f9ffa13ada",
}
EXTRAS={"event_write":3,"event_step":6}
SCALARS={**schedule_set.MODULES,**{k:k for k in EXTRAS}}
ARITIES={**schedule_set.ARITIES,**EXTRAS}
HASHES={**schedule_set.pins(),"event_write":event_kernel.ELF,"event_step":fused_step.LIB}


def fixed():
    same({p:digest(HERE/p) for p in PINS},PINS,"archived manifests")
    manifest=read("schedule_lock.json")
    for p in ("event_kernel.json","event_fused.json"):
        record=read(p)
        for k,v in manifest.items():
            if k not in ("arguments_u64","artifacts"):
                same(record[k],v,k)
        manifest["artifacts"].update(record["artifacts"])
        manifest["arguments_u64"].update(record["arguments_u64"])
    same(manifest["arguments_u64"],ARITIES,"scalar exports")
    register=read("register_variants.json")
    for k in ("compiler","tree","files"):
        same(register[k],manifest[k],k)
    live=register["variants"]["live"]
    same(live["source"],digest(HERE/"register_live.hepta"),"edited HIA program")
    same(live["symbols"].keys(),{"f0"},"only byte export")
    return dict(scalar=manifest,buffer=dict(library="register_live",export="f0",
                extents=[68,88,68],access=["read","write","read"],entry=live),
                components=PINS,installation=False,authority=False)


def packed(data):
    return (json.dumps(data,sort_keys=True,indent=2)+"\n").encode()


def inventory(folder,manifest):
    entries={**manifest["scalar"]["artifacts"],"register_live":manifest["buffer"]["entry"]}
    names={"manifest.json"}|{k+".so" for k in entries}
    same({p.name for p in folder.iterdir() if p.is_file() and not p.is_symlink()},names,"candidate files")
    same(len(list(folder.iterdir())),len(names),"no additions")
    same((folder/"manifest.json").read_bytes(),packed(manifest),"joint lock")
    same(len({v["elf"] for v in entries.values()}),21,"distinct images")
    return dict(lock=digest(folder/"manifest.json"),sealed=len(entries),
                exports=sum(len(v["symbols"]) for v in entries.values()),
                text_bytes=sum(v["text_bytes"] for v in entries.values()),
                elf_bytes=sum(v["elf_bytes"] for v in entries.values()))


def build(compiler,repo,folder):
    manifest=fixed()
    same(packed(manifest),(HERE/LOCK).read_bytes(),"frozen candidate")
    with TemporaryDirectory(dir=folder.parent) as temp:
        work=Path(temp)
        scalar=artifact_set.build_pinned(compiler,work/"scalar",SCALARS,ARITIES,HASHES)
        same(scalar,manifest["scalar"],"20 scalar modules")
        same(mem_image.build(compiler,repo,work/"original"),read("pair_lock.json"),"upstream")
        with contextlib.redirect_stdout(sys.stderr):
            register_edit.build(work/"original",compiler,work/"edit")
        same(digest(work/"edit/variants.json"),PINS["register_variants.json"],"all variants")
        out=work/"distribution"
        out.mkdir(mode=0o700)
        for k in SCALARS:
            shutil.copyfile(work/"scalar"/(k+".so"),out/(k+".so"))
        shutil.copyfile(work/"edit/live/register.so",out/"register_live.so")
        (out/"manifest.json").write_bytes(packed(manifest))
        status=inventory(out,manifest)
        if folder.exists() or folder.is_symlink():
            raise FileExistsError("use a fresh destination")
        out.rename(folder)
    return status


class Candidate(schedule_set.Package):
    def __init__(self,folder):
        joint=fixed()
        same(packed(joint),(HERE/LOCK).read_bytes(),"distribution")
        self.info=inventory(folder,joint)
        manifest=joint["scalar"]
        # Scalar and borrowed buffer functions use different argument types.
        from collections import Counter
        self.calls,self.ops,self.owned=Counter(),{},[]
        for name,stem in SCALARS.items():
            spec=manifest["artifacts"][name]
            same(spec["source"],stem+".hepta","source name")
            same(digest(HERE/spec["source"]),spec["source_sha256"],"source bytes")
            same(spec["elf"],HASHES[name],"image pin")
            self.ops.update(artifact_set.sealed_load(folder/(name+".so"),spec,self.owned,ARITIES))
        same(sorted(self.ops),sorted(ARITIES),"scalar exports")
        self.memory=image(folder/"register_live.so",joint["buffer"]["entry"],"f0",self.owned)
        self.memory.argtypes=[ct.c_void_p,ct.c_uint64]*3
        same(len(set(self.owned)),21,"one descriptor per image")


class Streams(fused_step.Joined):
    def __init__(self,api):
        self.fds=[]  # Candidate owns all images until the one-shot worker exits.
        self.text=api.info["text_bytes"]
        self.register=api.memory
        self.temporal=api.ops["temporal_q24"]
        self.gate=api.ops["event_write"]
        self.joint=api.ops["event_step"]
        self.count=[0]*4


if __name__=="__main__":
    if sys.argv[1:]==["manifest"]:
        sys.stdout.buffer.write(packed(fixed()))
    else:
        print(json.dumps(build(*(Path(x).resolve() for x in sys.argv[1:])),sort_keys=True))
