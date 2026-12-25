"""Rebuild a single upstream temporal numerical module under both pinned compilers."""
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys

from artifact_set import layout
from replay import HERE,digest,same

NAME="neuron_temporal_credit"
JOINT="8c1456bad6b6169c68591fece26f2da111d82b06"
REVISIONS={"joint":("ef784f65c50bcc3c72ffffbb715caadcf0f96b44","1d6c32f6de96017fb85230d324098c79e5f900b4"),
           "candidate":("62649f3b05e84ef1309837de52958ca6df8fb923","5ce608adbd4992fe545ec1558fa1842155e6409b")}
PINS={"joint_module_roles.json":"a95d62926bdfcc42ecc342a60a97778d92f505f7e2e1ceb97cc424a0e3977fb5",
      "toolchain.json":"e1ccf37ac692ac07dfd4c50e8bbc3a36bc36e4744cf824d6ca832bc971ea0996",
      NAME+".hepta":"389c41cea43b19fec5c21b5a16d0f1a728a29aaeaa2700fae2eb551bd051d4af",
      NAME+".contract.json":"e113e73d8e5837538db5729b0da997626b934e4ed20fc30280cfb66bde0475e0"}
DRIVER="""
import json,sys
from pathlib import Path
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import build_program_machine
p=assemble_program(Path(sys.argv[1]).read_bytes())
r=build_program_machine(p,Path(sys.argv[2]),kind='object',foreign_buffer_exports=(('f0',1048576),))
print(json.dumps(r))
"""


def git(directory,*args):
    return subprocess.check_output(["git",*args],cwd=directory)


def tree(repo,revision,expected,dest):
    same(git(repo,"rev-parse",revision+":hepta").decode().strip(),expected,"compiler")
    entries=git(repo,"ls-tree","-r","-z",revision,"--","hepta").split(b"\0")[:-1]
    want=set()
    for line in entries:
        meta,name=line.split(b"\t",1)
        p=dest/name.decode()
        if p.is_symlink() or not p.is_file():
            raise ValueError("package")
        raw=p.read_bytes()
        same(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),meta.split()[2].decode(),"compiler blob")
        want.add(p)
    same(want,{p for p in (dest/"hepta").rglob("*") if p.is_file()},"package closure")
    resources={}
    for name in ("pyproject.toml","docs/HIA_CORE_LOWERING_ABI.json","docs/HIA_CORE_EMITTER_ABI.json",
                 "docs/HIA_BYTE_WRAPPER_ABI.json","docs/HIA_MACHINE_OBJECT_ABI.json"):
        original=git(repo,"show",revision+":"+name)
        same((dest/name).read_bytes(),original,"build resource")
        resources[name]=sha256(original).hexdigest()
    return len(want),resources


def one(compiler,source,directory):
    directory.mkdir()
    def tool(*args):
        return json.loads(subprocess.check_output([sys.executable,"-B","-E","-s",*args],cwd=compiler))
    obj=directory/(NAME+".o")
    shared=directory/(NAME+".so")
    asm=tool("-m","hepta","check-assembly",source)
    core=tool("-m","hepta","verify",source)
    same([asm["accepted"],core["ok"],core["status"]],[True,True,"standalone_core_checked"],"parse")
    same(asm["source_sha256"],PINS[source.name],"source")
    same(asm["core_sha256"],core["program_sha256"],"verified")
    result=tool("-c",DRIVER,source,obj)
    same(result["core_sha256"],core["program_sha256"],"emission")
    same(result["foreign_buffer_exports"],[["f0",1048576]],"contract")
    same(result["object_sha256"],digest(obj),"object")
    claims=result["claims"]
    same([claims[k] for k in ("standalone_core_reverified","direct_machine_code","fallback_used",
                               "foreign_buffer_entrypoints_exposed")],[True,True,False,True],"emission")
    subprocess.run(["ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro",
                    "-z","now","--build-id=none",obj,"-lc","-o",shared],check=True)
    code=layout(shared,result["exports"])
    same(code["text_bytes"],result["machine_text_bytes"],"text")
    return dict(core=result["core_sha256"],profile=result["profile"],object=digest(obj),
                machine=result["machine_text_sha256"],implementation=result["implementation_sha256"],
                elf=digest(shared),elf_bytes=shared.stat().st_size,**code)


def build(repo,compiler,old_root,new_root,out):
    files={p:git(repo,"show",JOINT+":hia/"+p) for p in PINS}
    same({k:sha256(v).hexdigest() for k,v in files.items()},PINS,"upstream")
    catalog=json.loads(files["joint_module_roles.json"])
    toolchain=json.loads(files["toolchain.json"])
    [entry]=[v for v in catalog["modules"] if v["module"]==NAME]
    same([entry["entry_profile"],toolchain["borrowed_buffer_capacity"],entry["source_sha256"],
          toolchain["revision"],NAME in toolchain["modules"]],
         ["borrowed-buffers-u32-v1",1048576,PINS[NAME+".hepta"],REVISIONS["joint"][0],True],"upstream role")
    src=HERE.parents[1]/entry["hia_source"]
    same(src.read_bytes(),files[src.name],"local copy")
    contract=HERE.parents[1]/entry["abi_contract"]
    same(contract.read_bytes(),files[contract.name],"local ABI")
    out.mkdir()
    variants={}
    for k,root in [("joint",old_root),("candidate",new_root)]:
        commit,package=REVISIONS[k]
        count,resources=tree(compiler,commit,package,root)
        variants[k]=dict(compiler=commit,package=package,files=count,resources=resources,**one(root,src,out/k))
    record=dict(variants=variants,upstream=JOINT,role=entry["role"],files=PINS,entry="f0",
                source_git_blob=entry["source_git_blob"],abi="borrowed-buffers-u32-v1",
                ceiling=1048576,authority=False,production=False)
    (out/"manifest.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
    return record


if __name__=="__main__":
    r=build(*(Path(q).resolve() for q in sys.argv[1:]))
    for k,v in r["variants"].items():
        print(k,v["core"],v["elf"],v["text_bytes"])
