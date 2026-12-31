"""Lower the one pinned HIA program to checked C. No model equations in this backend."""
import json
from transition import check

ALLOWED = {
    "82a22985603a1d41336000f67952e6cfa938449bea334b014bcef1078a118962",
    "c371e74162297f117b1d336e2e6178b24d44b01a36aa6b4a24fac388be08a990",
}
HEADER = """
#include <stdint.h>
#include <string.h>
typedef uint64_t U;
typedef struct { unsigned char *p; U n; } B;
_Static_assert(sizeof(size_t)==8, "64-bit host only");
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error Need little-endian
#endif
"""
ENTRY = """
U checked(const void *p,U n,const void *s,U m,void *d,U k){
    U ret;
    if (f_bank((B){(unsigned char*)p,n},(B){(unsigned char*)s,m},(B){d,k},&ret)) return 2;
    return ret;
}
"""


def ctype(p):
    return dict(u32="U", u64="U", usize="U", bool="U", readbuf="B", mutbuf="B")[p["type"]]


def operation(op):
    kind, args, attrs = op["op"], op["args"], op["attrs"]
    z = op["out"][0]["name"] if op["out"] else None
    pairs = {"bit.and": "&", "bool.and": "&&", "bool.or": "||",
             "compare.eq": "==", "compare.lt": "<", "int.div.checked": "/",
             "int.shr.checked": ">>", "int.shl.checked": "<<"}
    if kind in ("int.add.checked", "int.sub.checked", "int.mul.checked"):
        k = kind.split(".")[1]
        return f"if (__builtin_{k}_overflow({args[0]},{args[1]},&{z})) return 1;"
    if kind in pairs:
        a, b = args
        guard = {"int.div.checked": f"{b}==0", "int.shr.checked": f"{b}>=64",
                 "int.shl.checked": f"{b}>=64 || {a}>(UINT64_MAX>>{b})"}.get(kind, "0")
        return f"if ({guard}) return 1; {z}={a}{pairs[kind]}{b};"
    if kind == "select":
        return f"{z}={args[0]}?{args[1]}:{args[2]};"
    if kind in ("buffer.load.u64.le", "buffer.store.u64.le"):
        a, b = args[:2]
        guard = f"if ({a}.n<8 || {b}>{a}.n-8) return 1;"
        if z:
            return guard + f"memcpy(&{z},{a}.p+{b},8);"
        return guard + f"memcpy({a}.p+{b},&{args[2]},8);"
    if kind == "buffer.len":
        return f"{z}={args[0]}.n;"
    if kind == "int.cast":
        check(attrs["mode"] == "checked")  # Only usize <-> u64 in pinned programs.
        return f"{z}={args[0]};"
    if kind == "const":
        return f"{z}=UINT64_C({attrs['value']});"
    if kind == "call":
        return "if (f_"+attrs["function"]+"("+",".join(args)+",&"+z+")) return 1;"
    raise ValueError(kind)


def lower(ir):
    check(ir.sha256 in ALLOWED, "unrecognized program")
    lines = [HEADER]
    for f in json.loads(ir.canonical_bytes)["functions"]:
        args = [ctype(p)+" "+p["name"] for p in f["params"]]
        lines.append("static int f_"+f["name"]+"("+",".join(args)+", U *value){")
        blocks = {b["id"]: b for b in f["blocks"]}
        for b in f["blocks"]:
            values = [] if b["id"] == f["entry"] else list(b["params"])
            for op in b["ops"]:
                values.extend(op["out"])
            for p in values:
                lines.append(ctype(p)+" "+p["name"]+";")

        def jump(t):
            # Parallel copy with a distinct temporary for each target parameter.
            dest = blocks[t["target"]]["params"]
            check(len(dest) == len(t["args"]))
            lines.append("{")
            for i, (p, a) in enumerate(zip(dest, t["args"])):
                lines.append(f"{ctype(p)} tmp{i}={a};")
            for i, p in enumerate(dest):
                lines.append(f"{p['name']}=tmp{i};")
            lines.append("goto label_"+t["target"]+";}")

        lines.append("goto label_"+f["entry"]+";")
        for b in f["blocks"]:
            lines.append("label_"+b["id"]+":")
            lines.extend(map(operation, b["ops"]))
            t = b["term"]
            if t["op"] == "ret":
                lines.append("*value="+t["values"][0]+"; return 0;")
            elif t["op"] == "jump":
                jump(t)
            else:
                check(t["op"] == "branch")
                lines.append("if ("+t["cond"]+")")
                jump(t["then"])
                lines.append("else")
                jump(t["else"])
        lines.append("}")
    return "\n".join(lines+[ENTRY])
