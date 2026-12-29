"""Isolated native HIA profile for fully checked little-endian words."""
import json
from pathlib import Path
import re
import sys

from fp_bootstrap import (check,OPS,translator,AUTHOR,COMPILER,REV,pinned,compile_bytes,
                          FAMILY,digest)

PLAN = "7442fd082e5a2baf29a993b0a92a16e78830ee4a"
WORDS = ("buffer.load64","buffer.store64")
HERE = Path(__file__).resolve().parent


def little(hexbytes):
    return int.from_bytes(bytes.fromhex(hexbytes),"little")


def extend():
    return f"""    if op == @buffer.load64@ or op == @buffer.store64@:
        loan_access(w, a)
        if (at != 6 and at != 7) or bt != 2:
            return fail(w, 29)
        if op == @buffer.load64@:
            if n != 2 or t != 1:
                return fail(w, 30)
        else:
            if n != 3 or t != 0 or at != 7 or variable(w, get(w, ARGS + 16)) != 1:
                return fail(w, 30)
        load_var(o, w, 1, b, 0)
        load_var(o, w, 2, a, 1)
        # rcx=offset, rdx=length. Reject subtraction underflow, then
        # reject a remainder below eight before any user memory access.
        emit_bytes(o, w, {little('48 29 ca 73 02 0f 0b')}, 7)
        emit8(o, w, {little('48 83 fa 08 73 02 0f 0b')})
        load_var(o, w, 0, a, 0)
        if op == @buffer.load64@:
            emit4(o, w, {little('48 8b 04 08')})
        else:
            load_var(o, w, 2, get(w, ARGS + 16), 0)
            emit4(o, w, {little('48 89 14 08')})
        return 0
"""


def shorten(source):
    # Fold only adjacent literal byte emissions in the same straight-line
    # section. Stock emit_bytes preserves prefix writes and counter updates
    # even for a short output. No semantic checks are omitted.
    lines = source.splitlines(keepends=True)
    folded = []
    i = total = groups = 0
    byte = re.compile(r"^( +)emit\(o, w, ([0-9]{1,3})\)\n$")
    while i<len(lines):
        data = []
        for line in lines[i:i+8]:
            m = byte.match(line)
            if not m or int(m[2])>255 or (data and m[1]!=indent):
                break
            indent = m[1]
            data.append(int(m[2]))
        if len(data)>=3:
            value = int.from_bytes(data,"little")
            check(value.to_bytes(len(data),"little")==bytes(data),"literal")
            folded.append(f"{indent}emit_bytes(o, w, {value}, {len(data)})\n")
            i += len(data)
            groups += 1
            total += len(data)
        else:
            folded.append(lines[i])
            i += 1
    return "".join(folded),groups,total


def splice(text,anchor,changed):
    check(text.count(anchor)==1,"anchor "+anchor)
    return text.replace(anchor,changed)


def profile(text):
    old = "    require_effects(w, instruction_effects(op))"
    text = splice(text,old,"""    if op == @buffer.load64@:
        require_effects(w, instruction_effects(@buffer.load@))
    else:
        if op == @buffer.store64@:
            require_effects(w, instruction_effects(@buffer.store@))
        else:
            require_effects(w, instruction_effects(op))""")
    text = splice(text,"if op != @buffer.store@ and op != @buffer.swap@",
               "if op != @buffer.store@ and op != @buffer.store64@ and op != @buffer.swap@")
    loc = "    return operation(o, w, op, n, a, b, at, bt, t)"
    text = splice(text,loc,extend()+loc)
    loc = "    if op == @int.add.wrap@:"
    return shorten(splice(text,loc,translator()+loc))


def author(root):
    sys.path.insert(0,str(root))
    from tools import generate_hia_selfhost as g
    check(Path(g.__file__).resolve()==root/"tools/generate_hia_selfhost.py","author")
    def program():
        doc,_ = g.document()
        return g.render_assembly(doc).encode(),sum(len(b["ops"])
                for f in doc["functions"] for b in f["blocks"])
    original,before = program()
    check(original==(root/"examples/hia_bootstrap/selfhost.hepta").read_bytes(),"stock")
    saved,words = g.SOURCE,g.W
    ex = OPS+WORDS
    check(not set(ex).intersection(words),"ops")
    try:
        g.W = {**words,**{op:max(words.values())+1+i for i,op in enumerate(ex)}}
        g.SOURCE,folds,total = profile(saved)
        body,after = program()
    finally:
        g.SOURCE,g.W = saved,words
    check(body.startswith(FAMILY+b"selfhost\n"),"header")
    return (FAMILY+b"selfhost_exec\n"+body.split(b"\n",1)[1],
            dict(before=before,after=after,limit=g.MAX_INSTRUCTIONS,folds=folds,byte_calls=total))


def run(root,seed,out):
    pinned(root,seed)
    code,info = author(root)
    from tools.qualify_hia_selfhost_cli import inspect_executable
    print(info,flush=True)
    check(info["after"]<=info["limit"]==8192,"count")
    out.mkdir(mode=0o700)
    src = out/"compiler.hepta"
    src.write_bytes(code)
    exe = seed
    images = []
    for i in range(3):
        stage = compile_bytes(exe,code)
        print(i,stage.returncode,len(stage.stdout),stage.stderr[:120],flush=True)
        check(not stage.returncode and not stage.stderr and stage.stdout,"compile")
        inspect_executable(stage.stdout)
        exe = out/("compiler"+str(i))
        exe.write_bytes(stage.stdout)
        exe.chmod(0o500)
        images.append(digest(exe))
    check(len(set(images))==1 and images[0]!=COMPILER,"fixed point")
    pinned(root,seed)
    receipt = dict(plan=PLAN,author=AUTHOR,revision=REV,seed=COMPILER,source=digest(src),
            ops=OPS+WORDS,counts=info,images=images,bytes=exe.stat().st_size,
            scripts={k:digest(HERE/k) for k in ("word_bootstrap.py","fp_bootstrap.py")},
            production=False,settlement=False)
    (out/"word_receipt.json").write_text(json.dumps(receipt,sort_keys=True)+"\n")
    print(json.dumps(receipt),flush=True)


if __name__=="__main__":
    run(*(Path(a).resolve() for a in sys.argv[1:]))
