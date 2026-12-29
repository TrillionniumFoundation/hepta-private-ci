"""Author an isolated HIA compiler profile and build it with native HIA.

Use only the upstream authoring library for the compiler source. The upstream
compiler and two generations of freshly compiled HIA consume textual HIA bytes.
No production compiler, loader, or admission policy is changed.
"""
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys

from interval_build import REV,COMPILER,check,digest

AUTHOR = "3c31aebb1114987142c14742cd10ee3efb6967fb25b74c7d1fdb5620947466a0"
OPS = ("fp64.add","fp64.sub","fp64.mul","fp64.div")
FAMILY = b"hia-asm.v1 hepta.hia.program.v8 "


def translator():
    # Stock code checked arity and equal integer types, and loaded rax, rcx.
    # x86-64 SysV, low lanes only. movq xmm0,rax / movq xmm1,rcx /
    # {add,sub,mul,div}sd xmm0,xmm1 / movq rax,xmm0. No fused operation.
    head = bytes.fromhex("66 48 0f 6e c0 66 48 0f 6e c9 f2 0f")
    tail = bytes.fromhex("c1 66 48 0f 7e c0")
    def middle(op):
        return int.from_bytes(head[8:]+bytes((op,))+tail[:3],"little")
    end = int.from_bytes(tail[3:]+b"\x90","little")
    return f"""    if op >= @fp64.add@ and op <= @fp64.div@:
        if t != 1:
            return fail(w, 34)
        emit8(o, w, {int.from_bytes(head[:8],"little")})
        mid = choose(op == @fp64.sub@, {middle(92)}, {middle(88)})
        mid = choose(op == @fp64.mul@, {middle(89)}, mid)
        mid = choose(op == @fp64.div@, {middle(94)}, mid)
        emit8(o, w, mid)
        emit4(o, w, {end})
        return 0
"""


def pinned(root,seed):
    check(digest(seed)==COMPILER and
          digest(root/"tools/generate_hia_selfhost.py")==AUTHOR,"toolchain")
    for args,expected in [(("rev-parse","HEAD"),REV),
                          (("status","--porcelain","--untracked-files=no"),"")]:
        raw = subprocess.check_output(["git",*args],cwd=root)
        check(raw.decode().strip()==expected,"checkout")


def author(root):
    sys.path.insert(0,str(root))
    from tools import generate_hia_selfhost as g
    check(Path(g.__file__).resolve()==root/"tools/generate_hia_selfhost.py","author")
    def program():
        doc,_ = g.document()
        return g.render_assembly(doc).encode(),sum(len(b["ops"])
                   for f in doc["functions"] for b in f["blocks"])
    baseline,n = program()
    check(baseline==(root/"examples/hia_bootstrap/selfhost.hepta").read_bytes(),"rebuild")
    previous,words = g.SOURCE,g.W
    anchor = "    if op == @int.add.wrap@:"
    check(previous.count(anchor)==1 and not set(words).intersection(OPS),"position")
    try:
        g.W = {**words,**{op:max(words.values())+1+i for i,op in enumerate(OPS)}}
        g.SOURCE = previous.replace(anchor,translator()+anchor)
        body,m = program()
    finally:
        g.W,g.SOURCE = words,previous
    check(body.startswith(FAMILY+b"selfhost\n"),"header")
    return (FAMILY+b"selfhost_exec\n"+body.split(b"\n",1)[1],
            dict(before=n,after=m,limit=g.MAX_INSTRUCTIONS))


def compile_bytes(compiler,raw,timeout=60):
    return subprocess.run([str(compiler.resolve())],input=raw,env={"PATH":""},
                          capture_output=True,timeout=timeout,check=False)


def bootstrap(root,seed,out):
    pinned(root,seed)
    code,counts = author(root)
    from tools.qualify_hia_selfhost_cli import inspect_executable
    print(len(code),counts,flush=True)
    check(counts["after"]<=counts["limit"],"instruction ceiling")
    out.mkdir(mode=0o700)
    source = out/"compiler.hepta"
    source.write_bytes(code)
    current = seed
    chain = []
    for i in range(3):
        stage = compile_bytes(current,code)
        print(i,stage.returncode,len(stage.stdout),stage.stderr[:128],flush=True)
        check(not stage.returncode and not stage.stderr and stage.stdout,"stage")
        inspect_executable(stage.stdout)
        image = out/("compiler"+str(i))
        image.write_bytes(stage.stdout)
        image.chmod(0o500)
        chain.append(digest(image))
        current = image
    check(len(set(chain))==1 and chain[0]!=COMPILER,"fixed point")
    pinned(root,seed)
    receipt = dict(tool=REV,seed=COMPILER,author=AUTHOR,extension=digest(Path(__file__)),
                   ops=OPS,counts=counts,source=digest(source),images=chain,
                   compiler_bytes=current.stat().st_size,experimental=True,
                   source_authoring="Python",machine_emitter="native HIA",stock=False)
    (out/"receipt.json").write_text(json.dumps(receipt,sort_keys=True)+"\n")
    print(json.dumps(receipt,sort_keys=True))


if __name__=="__main__":
    bootstrap(*(Path(x).resolve() for x in sys.argv[1:]))
