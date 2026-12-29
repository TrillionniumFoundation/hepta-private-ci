"""Unroll only the three fixed trip-count HIA buffer helpers.

No widening, unchecked indexing, reduction reordering or change to fp64.*.
"""
import json
from pathlib import Path
import sys

from fp_bootstrap import check,digest,pinned
from fp_compile import entries,emit

IMAGE = "9840baa14c7d2b421fe25cdce2bf27c542263938ef9406b35732924fb3477594"


def helper(name):
    check(name in ("read_work","fp64_read","fp64_put"),"helper")
    put = name=="fp64_put"
    inputs = "v0:"+("readbuf" if name=="fp64_read" else "mutbuf")+",v1:u64"+(",v2:u64" if put else "")
    lines = [f"fn {name}({inputs}) -> (u64) effects(read,write,trap) entry(b0)",
             f"block b0({inputs})"]
    idx = 3 if put else 2
    def op(code,kind="u64"):
        nonlocal idx
        key = "v"+str(idx)
        lines.append(f"  {key}:{kind} = {code}")
        idx += 1
        return key
    def constant(n):
        return op('const() {"value":'+str(n)+'}')
    total = None
    for i in range(8):
        # Access order, offset wrapping and per-byte bounds checks are preserved.
        off = "v1" if not i else op(f"int.add.wrap(v1,{constant(i)})")
        pos = op(f'int.cast({off}) {{"mode":"wrap"}}',"usize")
        if put:
            mask = "v2" if not i else op(f"int.shr.checked(v2,{constant(8*i)})")
            byte = op(f'int.cast({mask}) {{"mode":"wrap"}}',"u8")
            lines.append(f"  _ = buffer.store(v0,{pos},{byte})")
        else:
            byte = op(f"buffer.load(v0,{pos})","u8")
            digit = op(f'int.cast({byte}) {{"mode":"wrap"}}')
            if i:
                digit = op(f"int.shl.checked({digit},{constant(8*i)})")
                total = op(f"bit.or({total},{digit})")
            else:
                total = digit
    result = constant(0) if put else total
    return "\n".join(lines+[f"  ret({result})","end",""])


def expand(name,code):
    check(name in ("arithmetic","sequence"),"program")
    methods = (("read_work",) if name=="sequence" else ())+("fp64_read","fp64_put")
    x = code.decode()
    pre,tail = x.split("fn "+methods[0]+"(")
    check([part.split("(")[0] for part in tail.split("\nfn ")[1:]]==list(methods[1:]),"suffix")
    check(tail.count("jump b1(")==2*len(methods) and tail.endswith("end\n"),"loop")
    return (pre+"".join(map(helper,methods))).encode()


def run(tool,seed,source,compiler,proof,out):
    pinned(tool,seed)
    check(digest(proof)==IMAGE,"prior")
    prior = json.loads(proof.read_bytes())
    check(prior["compiler"]["images"]==[digest(compiler)]*3,"compiler")
    sys.path.insert(0,str(tool))
    programs,raw = entries(source)
    check(raw==prior["stock_reference"],"source")
    out.mkdir(mode=0o700)
    builds = {}
    for name,src in programs.items():
        base = prior["programs"][name]
        from hashlib import sha256
        check(sha256(src).hexdigest()==base["source"],"original")
        new = expand(name,src)
        a,b = [emit(compiler,new,out/(name+str(i))) for i in range(2)]
        check(a==b and a["instructions"]==base["instructions"] and
              a["linker"]==base["linker"],"repeat")
        builds[name] = a
    pinned(tool,seed)
    report = dict(programs=builds,base=IMAGE,compiler=prior["compiler"],
                  builder=digest(Path(__file__)),experimental=True,active=False)
    (out/"images.json").write_text(json.dumps(report,sort_keys=True)+"\n")


if __name__=="__main__":
    run(*(Path(a).resolve() for a in sys.argv[1:]))
