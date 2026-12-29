"""Build old and checked-word programs using the same native compiler."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from word_bootstrap import PLAN,check,digest,pinned,compile_bytes,HERE
from fp_compile import entries,emit
from fp_unroll import expand,helper
from prefix_build import program
from prefix_machine import MANIFEST

BOOT = "79157cde2eb956f365f1be1a7e42e89bda306510fd16410b04ee34627a12e444"
PRIOR = "63cf1869970c5d08a3ca015c403df7ae6f151dd770190f3629b86299f2c71947"


def word(name):
    check(name in ("fp64_read","read_work","fp64_put"),"helper")
    put = name=="fp64_put"
    args = "v0:"+("readbuf" if name=="fp64_read" else "mutbuf")+",v1:u64"+(",v2:u64" if put else "")
    lines = [f"fn {name}({args}) -> (u64) effects(read,write,trap) entry(b0)",
             f"block b0({args})"]
    if put:
        lines += ['  v3:usize = int.cast(v1) {"mode":"wrap"}',
                  '  _ = buffer.store64(v0,v3,v2)','  v4:u64 = const() {"value":0}','  ret(v4)']
    else:
        lines += ['  v2:usize = int.cast(v1) {"mode":"wrap"}',
                  '  v3:u64 = buffer.load64(v0,v2)','  ret(v3)']
    return "\n".join(lines+["end",""])


def substitute(raw):
    for name in ("fp64_read","read_work","fp64_put"):
        old = helper(name).encode()
        if name=="read_work" and old not in raw:
            continue
        check(raw.count(old)==1,"helper "+name)
        raw = raw.replace(old,word(name).encode())
    return raw


def probe():
    return b"""hia-asm.v1 hepta.hia.program.v8 selfhost_elf
fn f0(v0:readbuf,v1:mutbuf,v2:mutbuf) -> (u32) effects(read,write,trap) entry(b0)
block b0(v0:readbuf,v1:mutbuf,v2:mutbuf)
  v3:usize = const() {"value":1}
  v4:u64 = buffer.load64(v0,v3)
  _ = buffer.store64(v1,v3,v4)
  v5:u32 = const() {"value":0}
  ret(v5)
end
"""


def run(tool,seed,source,folder,out):
    pinned(tool,seed)
    sys.path.insert(0,str(tool))
    pin = folder/"word_receipt.json"
    check(digest(pin)==BOOT,"boot")
    info = json.loads(pin.read_bytes())
    exe = folder/"compiler2"
    check(info["plan"]==PLAN and info["images"]==[digest(exe)]*3,"compiler")
    for k,h in info["scripts"].items():
        check(digest(HERE/k)==h,k)
    old = HERE/"unroll_images.json"
    orig = HERE/"prefix_image.json"
    check(digest(old)==PRIOR and digest(orig)==MANIFEST,"base")
    summary = json.loads(old.read_bytes())["programs"]
    summary["route"] = json.loads(orig.read_bytes())["image"]
    prior,_ = entries(source)
    out.mkdir(mode=0o700)
    results = {}
    def build(key,code):
        a,b = [emit(exe,code,out/(key+str(i))) for i in range(2)]
        check(a==b,"repeat")
        results[key] = a
        return a
    for name,base in summary.items():
        raw = program() if name=="route" else expand(name,prior[name])
        check(sha256(raw).hexdigest()==base["source"],"original")
        check(build(name+"_legacy",raw)==base,"object identity")
        x = build(name,substitute(raw))
        check(x["instructions"]==base["instructions"] and x["linker"]==base["linker"],"float")
    good = probe()
    build("unaligned",good)
    errors = []
    for src,dst in [(b"v4:u64",b"v4:u8"),(b"load64(v0,v3)",b"load64(v0)"),
                    (b"load64(v0,v3)",b"load64(v0,v3,v3)"),(b"v3:usize",b"v3:u64"),
                    (b"store64(v1,v3,v4)",b"store64(v0,v3,v4)"),
                    (b"store64(v1,v3,v4)",b"store64(v1,v3,v3)"),
                    (b"store64(v1,v3,v4)",b"store64(v1,v3)"),
                    (b"read,write,trap",b"read,trap"),(b"read,write,trap",b"read,write"),
                    (b"read,write,trap",b"write,trap")]:
        check(good.count(src)==1,"test")
        rejected = compile_bytes(exe,good.replace(src,dst))
        check(rejected.returncode and not rejected.stdout,"invalid "+str(dst))
        errors.append(rejected.returncode)
    pinned(tool,seed)
    receipt = dict(plan=PLAN,boot=BOOT,image=digest(exe),prefix=MANIFEST,prior=PRIOR,programs=results,
            rejected=errors,script=digest(Path(__file__)),production=False,settlement=False)
    (out/"word_images.json").write_text(json.dumps(receipt,sort_keys=True)+"\n")
    print(json.dumps(receipt),flush=True)


if __name__=="__main__":
    run(*(Path(a).resolve() for a in sys.argv[1:]))
