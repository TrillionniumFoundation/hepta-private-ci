"""Compare the development backend with the joint branch's locked B3 on eight real components."""
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from joint_seed import BOOT,JOINT,blob,check,digest,validate,wire

MODULES=["memory_cell_q12_dot","memory_cell_q12_clip","memory_cell_q12_logits","neuron_plasticity","neuron_temporal_credit","neuron_calibration","ndu_recursive","intuition_calibrated"]


def run(*args):
    return subprocess.check_output(args,timeout=120)


def image(path,symbol,helpers=()):
    info=run("readelf","-WS",path).decode()
    m=re.search(r"\]\s+\.text\s+PROGBITS\s+(\w+)\s+(\w+)\s+(\w+)\s+\d+\s+AX\s",info)
    address,offset,size=[int(v,16) for v in m.groups()]
    text=path.read_bytes()[offset:offset+size]
    check(len(text)==size and size>0)
    positions={}
    for entry in run("nm","-D","--defined-only",path).decode().splitlines():
        pos,kind,name=entry.split()
        pc=int(pos,16)
        check(kind=="T" and name not in positions and address<=pc<address+size)
        positions[name]=pc-address
    check(symbol in positions and set(positions)<={symbol,*helpers})
    return dict(elf=digest(path.read_bytes()),symbols={symbol:positions[symbol]},
                helpers=sorted(set(positions)-{symbol}),
                text_bytes=size,text_sha256=digest(text))


def text_object(file):
    info=run("readelf","-WS",file).decode()
    m=re.search(r"\]\s+\.text\s+PROGBITS\s+\w+\s+(\w+)\s+(\w+)\s+\d+\s+AX\s",info)
    start,length=(int(v,16) for v in m.groups())
    data=file.read_bytes()[start:start+length]
    check(len(data)==length and length)
    return digest(data)


def build(src,repo,generations,out):
    spec=validate(src,repo)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from hepta.object_symbols import inspect_object_symbols
    from tools.qualify_hia_selfhost import compile_stage,inspect_selfhost_object
    manifests=blob(repo,JOINT,"hia/joint_module_roles.json")
    records=json.loads(manifests)
    index={t["module"]:t for t in records["modules"]}
    check(len(index)==len(records["modules"]))
    compiler=generations/"B3.image.bin"
    check(digest(compiler.read_bytes())==BOOT)
    out.mkdir(mode=0o700)
    compiled={}
    objects=[]
    for name in MODULES:
        row=index[name]
        check(row["role"]=="current_opt_in_production")
        check(name in spec["modules"] and row["entry_profile"]=="borrowed-buffers-u32-v1")
        check(spec["entry_profiles"].get(name,"borrowed-buffers-u32-v1")==row["entry_profile"])
        path="hia/"+name+".hepta"
        raw=blob(repo,JOINT,path)
        check(row["hia_source"]==path and digest(raw)==row["source_sha256"])
        parsed=assemble_program(raw)
        core=parsed.as_dict()
        check(core["schema"]=="hepta.hia.program.v9" and not core.get("exports"))
        fn=core["functions"][0]
        check(fn["name"]=="f0")
        header,body=raw.split(b"\n",1)
        check(header==("hia-asm.v1 "+core["schema"]+" "+core["module"]).encode())
        seed=out/(name+".seed.so")
        build_program_machine(parsed,seed,linker="ld",foreign_buffer_exports=(("f0",1048576),))
        renamed=b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n"+body
        obj,r=compile_stage(out,name,compiler,renamed,output_extension=".o")
        check(r["artifact_sha256"]==BOOT and r["source_unchanged"] is True)
        check(r["forbidden_compiler_modules_loaded"]==[])
        inspect_selfhost_object(obj.read_bytes())
        symbol="codex_hia_"+name
        named=out/(name+".named.o")
        run("objcopy","--redefine-sym=f0="+symbol,obj,named)
        check(inspect_object_symbols(named.read_bytes(),"ELF64",62)==
              {"defined":frozenset([symbol]),"undefined":frozenset()})
        text=text_object(obj)
        check(text_object(named)==text)
        lib=out/(name+".so")
        run("ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro",
            "-z","now","--build-id=none","--hash-style=gnu",named,"-o",lib)
        artifacts=image(lib,symbol)
        check(text==artifacts["text_sha256"])
        scalars=[line.split("(",1)[0][3:] for line in raw.decode().splitlines()
                 if line.startswith("fn ") and "buf" not in line]
        compiled[name]=dict(source=digest(raw),core=parsed.sha256,renamed=digest(renamed),
                            object=digest(obj.read_bytes()),named=digest(named.read_bytes()),
                            development=image(seed,"f0",scalars),selfhost=artifacts)
        objects.append(named)
    archive=out/"joint.a"
    run("ar","rcsD",archive,*objects)
    return dict(source=digest(Path(__file__).read_bytes()),compiler=BOOT,joint=JOINT,
                source_manifest=digest(manifests),artifacts=compiled,archive=digest(archive.read_bytes()))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(build(*(Path(p).resolve() for p in sys.argv[1:]))))
