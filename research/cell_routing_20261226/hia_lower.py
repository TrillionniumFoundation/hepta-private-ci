"""Typed block-to-C lowering of the readout's HIA subset, for trusted pinned sources."""
from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
E2 = "663378ef9540b389033c03f90dec2e673346b06ccec3b81dc51407ce28375d78"
E2_LINKED = "73da9851fd0125c52d358e76ab838c245748a34e27bb01aaa0762dfe723e1821"
FLAGS = ["-std=c11","-Wall","-Wextra","-Werror","-Wno-unused-variable","-O3",
         "-fno-fast-math","-ffp-contract=off","-frounding-math","-mfpmath=sse","-msse2",
         "-fno-strict-aliasing","-fno-ident","-shared","-fPIC","-Wl,--build-id=none"]
TYPES = dict(readbuf="Read",mutbuf="Write",u64="uint64_t",u32="uint32_t",
             u8="uint8_t",usize="uint64_t",bool="bool")
NUM = {"u64":64,"u32":32,"usize":64,"u8":8}
NAME = r"[A-Za-z_][A-Za-z_0-9]*"
LIB = {"fp64_read":(("readbuf","u64"),"u64"),
       "fp64_put":(("mutbuf","u64","u64"),"u64"),
       **{n:(("u64","u64"),"u64") for n in ("fp64_div","fp64_mul","signed_sum")}}
OPERATORS = {"int.add.wrap":"+","int.mul.wrap":"*","int.sub.wrap":"-",
             "bit.and":"&","bit.or":"|","bit.xor":"^","bool.and":"&&",
             "compare.eq":"==","compare.gt":">","compare.ge":">=",
             "compare.lt":"<","compare.le":"<="}


def check(v,msg):
    if not v:
        raise ValueError(msg)


def fields(s):
    parsed = {}
    for record in s.split(",") if s else ():
        name,t = record.split(":")
        check(re.fullmatch(NAME,name) and t in TYPES and name not in parsed,"field")
        parsed[name] = t
    return parsed


def actual(s):
    return s.split(",") if s else []


@dataclass
class Function:
    name: str
    args: dict
    output: str
    first: str
    blocks: dict = field(default_factory=dict)
    body: dict = field(default_factory=dict)

    def decl(self):
        args = ", ".join(f"{TYPES[t]} arg_{n}" for n,t in self.args.items()) or "void"
        return f"static inline {TYPES[self.output]} h_{self.name}({args})"


def parse(src):
    top,*lines = src.splitlines()
    check(re.fullmatch(r"hia-asm\.v1 hepta\.hia\.program\.v8 "+NAME,top),"preamble")
    defs = {}
    f = current = None
    for line in lines:
        if line.startswith("fn "):
            m = re.fullmatch(rf"fn ({NAME})\(([^)]*)\) -> \((\w+)\) effects\(read,write,trap\) entry\(({NAME})\)",line)
            check(m and f is None,"function")
            name,args,ret,first = m.groups()
            check(name not in LIB and name not in defs and ret in NUM,"signature")
            f = defs[name] = Function(name,fields(args),ret,first)
        elif line.startswith("block "):
            m = re.fullmatch(rf"block ({NAME})\(([^)]*)\)",line)
            check(f and m,"block")
            current,spec = m.groups()
            check(current not in f.blocks,"block duplicate")
            f.blocks[current] = fields(spec)
            f.body[current] = []
        elif line=="end":
            check(f and f.blocks.get(f.first)==f.args,"entry parameters")
            f = current = None
        else:
            check(f and current and line.startswith("  "),"body")
            f.body[current].append(line.strip())
    check(f is None and "f0" in defs,"incomplete")
    return defs


def expression(op,args,params,scope,t,sigs):
    check(t in TYPES and all(a in scope for a in args),"uses")
    types = tuple(scope[a] for a in args)
    x = ["v_"+a for a in args]
    if op=="const":
        check(not x and set(params)=={"value"} and t in NUM,"constant")
        v = params["value"]
        check(type(v) is int and 0<=v<1<<NUM[t],"integer width")
        return f"UINT64_C({v})"
    if op=="call":
        check(set(params)=={"function"},"call target")
        name = params["function"]
        check(sigs.get(name)==(types,t),"call signature")
        return f"h_{name}({', '.join(x)})"
    if op=="int.cast":
        check(params=={"mode":"wrap"} and t in NUM and len(x)==1 and types[0] in NUM,"cast")
        return f"({TYPES[t]}){x[0]}"
    check(not params,"attributes")
    if op in OPERATORS:
        a = "bool" if op=="bool.and" else "u64"
        out = "bool" if op.startswith("compare.") else a
        check(types==(a,a) and out==t,"binary")
        return f"({x[0]} {OPERATORS[op]} {x[1]})"
    if op=="select":
        check(types==("bool",t,t),"select")
        return f"({x[0]} ? {x[1]} : {x[2]})"
    if op=="buffer.len":
        check(types in (("readbuf",),("mutbuf",)) and t=="usize","length")
        return x[0]+".n"
    if op=="buffer.load":
        check(types==("mutbuf","usize") and t=="u8","byte")
        return f"byte_at({x[0]}, {x[1]})"
    if op in ("int.shl.checked","int.shr.checked"):
        check(types==("u64","u64") and t=="u64","shift")
        fn = "shift_left" if op=="int.shl.checked" else "shift_right"
        return f"{fn}({x[0]}, {x[1]})"
    raise ValueError("unsupported operation "+op)

def lower_function(f,sigs):
    lines = [f.decl()+" {"]
    for label,args in f.blocks.items():
        for n,t in args.items():
            lines.append(f"    {TYPES[t]} edge_{label}_{len(n)}_{n};")
    for n in f.args:
        lines.append(f"    edge_{f.first}_{len(n)}_{n} = arg_{n};")
    lines.append(f"    goto block_{f.first};")
    for label,formals in f.blocks.items():
        scope = formals.copy()
        lines.append(f"block_{label}: {{")
        for n,t in formals.items():
            lines.append(f"    const {TYPES[t]} v_{n} = edge_{label}_{len(n)}_{n};")
        *body,last = f.body[label]
        for line in body:
            m = re.fullmatch(rf"({NAME}):(\w+) = ([\w.]+)\(([^)]*)\)(?: (.+))?",line)
            check(m,"assignment")
            dst,t,op,args,attrs = m.groups()
            check(dst not in scope,"single assignment")
            e = expression(op,actual(args),json.loads(attrs or "{}"),scope,t,sigs)
            scope[dst] = t
            lines.append(f"    const {TYPES[t]} v_{dst} = {e};")

        def move(edge):
            m = re.fullmatch(rf"({NAME})\(([^)]*)\)",edge)
            check(m and m[1] in f.blocks,"target")
            dest = m[1]
            values = actual(m[2])
            # Do not write a source value during a self edge or a permutation.
            for (n,t),v in zip(f.blocks[dest].items(),values,strict=True):
                check(scope.get(v)==t,"edge type")
                lines.append(f"        edge_{dest}_{len(n)}_{n} = v_{v};")
            lines.append(f"        goto block_{dest};")

        if last.startswith("branch "):
            _,condition,t,fallback = last.split()
            check(scope.get(condition)=="bool","condition")
            lines.append(f"    if (v_{condition}) {{")
            move(t)
            lines.append("    } else {")
            move(fallback)
            lines.append("    }")
        elif last.startswith("jump "):
            move(last[5:])
        else:
            m = re.fullmatch(rf"ret\(({NAME})\)",last)
            check(m and scope.get(m[1])==f.output,"return")
            lines.append(f"    return v_{m[1]};")
        lines.append("}")
    lines.append("}")
    return "\n".join(lines)


def lower(src):
    defs = parse(src)
    sigs = {**LIB,**{n:(tuple(f.args.values()),f.output) for n,f in defs.items()}}
    check(sigs["f0"]==(("readbuf","mutbuf","mutbuf"),"u32"),"ABI")
    lines = [(ROOT/"hia_f64.h").read_text()]
    lines.extend(f.decl()+";" for f in defs.values())
    lines.extend(lower_function(f,sigs) for f in defs.values())
    lines.append("""
uint64_t f0(const uint8_t *src, uint64_t n, uint8_t *out, uint64_t m,
            uint8_t *tmp, uint64_t k) {
    if (!strict_binary64()) return 3;
    return h_f0((Read){src,n},(Write){out,m},(Write){tmp,k});
}
""")
    return "\n".join(lines)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def build(src,expected,directory):
    check(digest(src)==expected,"pin")
    directory.mkdir(mode=0o700)
    c = lower(src.read_text())
    (directory/"kernel.c").write_text(c)
    proofs = {}
    for tag,operation in (("first","a"),("second","b")):
        subprocess.run(["gcc",*FLAGS,"kernel.c","-o",operation+".so","-lm"],check=True,cwd=directory)
        proofs[tag] = digest(directory/(operation+".so"))
    check(proofs["first"]==proofs["second"],"reproducible binary")
    asm = subprocess.check_output(["objdump","-d","a.so"],cwd=directory,text=True)
    inst = {op:len(re.findall(r"\b"+op+r"\b",asm))
            for op in ("mulsd","addsd","divsd","mulpd","addpd","divpd")}
    check(not re.search(r"\bv?fn?m(add|sub)\w*\b",asm),"contraction")
    version = subprocess.check_output(["gcc","--version"],text=True).splitlines()[0]
    r = dict(source=expected,lowerer=digest(Path(__file__)),header=digest(ROOT/"hia_f64.h"),
             flags=FLAGS,compiler=version,c=digest(directory/"kernel.c"),objects=proofs,
             instructions=inst,bytes=(directory/"a.so").stat().st_size,
             backend="hia-asm-subset-v8-to-c",self_hosted=False)
    (directory/"build.json").write_text(json.dumps(r,sort_keys=True)+"\n")
    return r


if __name__=="__main__":
    linked = Path(sys.argv[2])
    fragment = ROOT/"e2_shard.hepta"
    check(digest(linked)==E2_LINKED and linked.read_bytes().startswith(fragment.read_bytes()),
          "matched self-hosted program")
    print(json.dumps(build(fragment,E2,Path(sys.argv[1])),sort_keys=True))
