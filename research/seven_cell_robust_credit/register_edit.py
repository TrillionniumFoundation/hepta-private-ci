"""Two explicit HIA source rewrites confined to one fixed, checked program."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from artifact_set import COMPILER_TREE,compiler_tree,layout
from mem_image import DRIVER,SOURCE
from replay import COMPILER,HERE,digest,same

HELPER=re.compile(r'^  (v\d+):u64 = call\((v\d+),(v\d+)(?:,(v\d+))?\) {"function":"(f[125])"}$')
CONST=re.compile(r'^  (v\d+):u64 = const\(\) {"value":(\d+)}$')
MAPPING=("direct","live")


def transform(source,variant):
    same(sha256(source).hexdigest(),SOURCE,"original HIA")
    if variant not in MAPPING:
        raise ValueError(variant)
    body,other=source.decode().split("\nend\n",1)
    counts=Counter(re.findall(r"\bv\d+\b",body))
    values={}
    out=[]
    stats=Counter()
    for line in body.splitlines():
        match=CONST.fullmatch(line)
        if match:
            k,v=match.groups()
            if k in values:
                raise ValueError("ambiguous definition")
            values[k]=int(v)
        call=HELPER.fullmatch(line)
        if not call:
            out.append(line)
            continue
        target,buf,index,item,fn=call.groups()
        at=values[index]
        if fn=="f5":
            same(counts[target],1,"store return unused")
            if not item or not 0<=at<10:
                raise ValueError("fixed output range")
            stats["stores"]+=1
        else:
            if item or not 0<=at<8:
                raise ValueError("fixed input range")
            if counts[target]==1 and variant=="live":
                stats["unused"]+=1
                continue
            stats["loads"]+=1
        name="offset"+target[1:]
        out.append(f'  {name}:usize = const() {{"value":{at*8}}}')
        if fn=="f5":
            out.append(f"  _ = buffer.store.u64.le({buf},{name},{item})")
        else:
            out.append(f"  {target}:u64 = buffer.load.u64.le({buf},{name})")
    same([stats["stores"],stats["loads"],stats["unused"]],
         [10,87,0] if variant=="direct" else [10,46,41],"edit inventory")
    return ("\n".join(out)+"\nend\n"+other).encode(),dict(stats)


def build(root,compiler,work):
    work.mkdir(mode=0o700)
    source=(root/"cell_persistent_register_q24.hepta").read_bytes()
    def tool(*args):
        return json.loads(subprocess.check_output([sys.executable,"-B","-E","-s",*args],cwd=compiler))
    info=dict(compiler=COMPILER,tree=COMPILER_TREE,files=compiler_tree(compiler),original=SOURCE,
              script=digest(Path(__file__)),variants={})
    for mode in MAPPING:
        code,stats=transform(source,mode)
        base=work/mode
        base.mkdir()
        src,obj,lib=[base/("register."+k) for k in ("hepta","o","so")]
        src.write_bytes(code)
        asm=tool("-m","hepta","check-assembly",src)
        core=tool("-m","hepta","verify",src)
        same([asm["accepted"],core["ok"],core["status"]],[True,True,"standalone_core_checked"],"verify")
        same(asm["source_sha256"],digest(src),"input")
        same(asm["core_sha256"],core["program_sha256"],"core")
        built=tool("-c",DRIVER,src,obj)
        same(built["core_sha256"],core["program_sha256"],"lowering")
        same(built["object_sha256"],digest(obj),"object")
        same(built["foreign_buffer_exports"],[["f0",88]],"ABI")
        same(built["exports"],["f0"],"export")
        same([built["claims"][k] for k in ("direct_machine_code","standalone_core_reverified",
                                          "fallback_used")],[True,True,False],"direct")
        subprocess.run(["ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro",
                        "-z","now","--build-id=none",obj,"-lc","-o",lib],check=True)
        info["variants"][mode]=dict(elf=digest(lib),elf_bytes=lib.stat().st_size,**layout(lib,["f0"]),
                **stats,source=digest(src),core=built["core_sha256"],object=digest(obj),
                machine=built["machine_text_sha256"],implementation=built["implementation_sha256"])
    (work/"variants.json").write_text(json.dumps(info,sort_keys=True,indent=2)+"\n")
    print([(k,r["text_bytes"]) for k,r in info["variants"].items()])


if __name__=="__main__":
    build(*(Path(p).resolve() for p in sys.argv[1:]))
